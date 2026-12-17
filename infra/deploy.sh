#!/usr/bin/env bash
# Deploy MYNDREX OpsPilot end-to-end to Azure UAE North (Dubai) in resource group rg-myndrex-opspilot-uaenorth.
# Strictly enforces personal tenant 99fbc4c9-7d7d-4d94-97da-f09f8ba94fe0 and subscription pd-sub-01.
# Never commits or prints any API keys or secrets.
set -euo pipefail

EXPECTED_TENANT="99fbc4c9-7d7d-4d94-97da-f09f8ba94fe0"
EXPECTED_SUB="pd-sub-01"
RG="rg-myndrex-opspilot-uaenorth"
LOCATION="uaenorth"
SUFFIX="${DEPLOY_SUFFIX:-$(az account show --query id -o tsv | tr -d '-' | cut -c1-6)}"

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

echo "=== 1. Verifying Azure tenant & subscription lock ==="
ACTIVE_TENANT="$(az account show --query tenantId -o tsv)"
if [ "${ACTIVE_TENANT}" != "${EXPECTED_TENANT}" ]; then
  echo "ERROR: Active tenant (${ACTIVE_TENANT}) does not match expected personal tenant (${EXPECTED_TENANT}). Aborting."
  exit 1
fi
az account set --subscription "${EXPECTED_SUB}"
SUB_ID="$(az account show --query id -o tsv)"
echo "Verified subscription: ${EXPECTED_SUB} (${SUB_ID}) in tenant ${ACTIVE_TENANT}"

echo "=== 2. Creating resource group ${RG} in ${LOCATION} ==="
az group create --name "${RG}" --location "${LOCATION}" -o none

ACR_NAME="acrmyndrex${SUFFIX}"
LAW_NAME="law-myndrex-${SUFFIX}"
AI_NAME="appi-myndrex-${SUFFIX}"
ST_NAME="stmyndrex${SUFFIX}"
KV_NAME="kv-myndrex-${SUFFIX}"
PG_NAME="pg-myndrex-${SUFFIX}"
CAE_NAME="cae-myndrex-${SUFFIX}"
CA_NAME="ca-myndrex-opspilot"

echo "=== 3. Provisioning Log Analytics + Application Insights (${LOCATION}) ==="
az monitor log-analytics workspace create -g "${RG}" -n "${LAW_NAME}" -l "${LOCATION}" -o none
LAW_ID="$(az monitor log-analytics workspace show -g "${RG}" -n "${LAW_NAME}" --query id -o tsv)"
LAW_CUSTOMER_ID="$(az monitor log-analytics workspace show -g "${RG}" -n "${LAW_NAME}" --query customerId -o tsv)"
LAW_KEY="$(az monitor log-analytics workspace get-shared-keys -g "${RG}" -n "${LAW_NAME}" --query primarySharedKey -o tsv)"

az extension add --name application-insights --upgrade -y -o none 2>/dev/null || true
az monitor app-insights component create \
  --app "${AI_NAME}" --location "${LOCATION}" --resource-group "${RG}" \
  --workspace "${LAW_ID}" -o none
APPINSIGHTS_CONN="$(az monitor app-insights component show --app "${AI_NAME}" -g "${RG}" --query connectionString -o tsv)"

echo "=== 4. Provisioning Azure Blob Storage (${ST_NAME}) for SOP Policies & Audit Snapshots ==="
az storage account create \
  --name "${ST_NAME}" --resource-group "${RG}" --location "${LOCATION}" \
  --sku Standard_LRS --kind StorageV2 --min-tls-version TLS1_2 \
  --allow-blob-public-access false -o none
ST_CONN="$(az storage account show-connection-string -g "${RG}" -n "${ST_NAME}" --query connectionString -o tsv)"
az storage container create --name sop-policies --connection-string "${ST_CONN}" -o none
az storage container create --name audit-snapshots --connection-string "${ST_CONN}" -o none

echo "=== 5. Provisioning Azure Key Vault (${KV_NAME}) with RBAC ==="
az keyvault create \
  --name "${KV_NAME}" --resource-group "${RG}" --location "${LOCATION}" \
  --enable-rbac-authorization true -o none
KV_ID="$(az keyvault show -n "${KV_NAME}" -g "${RG}" --query id -o tsv)"
USER_OID="$(az ad signed-in-user show --query id -o tsv)"
az role assignment create \
  --assignee-object-id "${USER_OID}" --assignee-principal-type User \
  --role "Key Vault Secrets Officer" --scope "${KV_ID}" -o none 2>/dev/null || true

echo "=== 6. Provisioning Azure Container Registry (${ACR_NAME}) & Remote Image Build ==="
az acr create --name "${ACR_NAME}" --resource-group "${RG}" --location "${LOCATION}" \
  --sku Basic --admin-enabled true -o none
az acr build --registry "${ACR_NAME}" --image "myndrex-opspilot:v1" .

ACR_SERVER="$(az acr show -n "${ACR_NAME}" -g "${RG}" --query loginServer -o tsv)"
ACR_USER="$(az acr credential show -n "${ACR_NAME}" -g "${RG}" --query username -o tsv)"
ACR_PASS="$(az acr credential show -n "${ACR_NAME}" -g "${RG}" --query 'passwords[0].value' -o tsv)"

echo "=== 7. Provisioning Azure Database for PostgreSQL Flexible Server (B1ms, ${LOCATION}) ==="
PG_ADMIN="myndrexadmin"
PG_PASS="$(python3 -c 'import secrets,string; print("Mx9!" + "".join(secrets.choice(string.ascii_letters+string.digits) for _ in range(18)))')"
DATABASE_URL_VAL=""
if az postgres flexible-server create \
  --resource-group "${RG}" --name "${PG_NAME}" --location "${LOCATION}" \
  --admin-user "${PG_ADMIN}" --admin-password "${PG_PASS}" \
  --sku-name Standard_B1ms --tier Burstable --storage-size 32 \
  --version 16 --public-access 0.0.0.0 --yes -o none; then
  az postgres flexible-server db create -g "${RG}" -s "${PG_NAME}" --name myndrex_erp -o none
  PG_HOST="${PG_NAME}.postgres.database.azure.com"
  DATABASE_URL_VAL="postgresql://${PG_ADMIN}:${PG_PASS}@${PG_HOST}:5432/myndrex_erp?sslmode=require"
  echo "PostgreSQL Flexible Server provisioned: ${PG_HOST}"
else
  echo "WARNING: PostgreSQL Flexible Server provisioning unavailable in ${LOCATION}; Container App will use local SQLite storage."
fi

echo "=== 8. Storing Secrets in Azure Key Vault (${KV_NAME}) ==="
set_kv_secret() {
  local sname="$1"
  local sval="$2"
  for attempt in 1 2 3 4 5; do
    if az keyvault secret set --vault-name "${KV_NAME}" --name "${sname}" --value "${sval}" -o none 2>/dev/null; then
      return 0
    fi
    echo "Waiting for Key Vault RBAC propagation (attempt ${attempt}/5)..."
    sleep 10
  done
  az keyvault secret set --vault-name "${KV_NAME}" --name "${sname}" --value "${sval}" -o none
}

if [ -n "${AZURE_AI_FOUNDRY_API_KEY:-}" ]; then
  set_kv_secret "azure-ai-foundry-api-key" "${AZURE_AI_FOUNDRY_API_KEY}"
fi
if [ -n "${DATABASE_URL_VAL}" ]; then
  set_kv_secret "database-url" "${DATABASE_URL_VAL}"
fi
set_kv_secret "storage-connection-string" "${ST_CONN}"
set_kv_secret "appinsights-connection-string" "${APPINSIGHTS_CONN}"

echo "=== 9. Deploying Azure Container App (${CA_NAME}) on HTTPS ==="
az extension add --name containerapp --upgrade -y -o none 2>/dev/null || true
az containerapp env create \
  --name "${CAE_NAME}" --resource-group "${RG}" --location "${LOCATION}" \
  --logs-workspace-id "${LAW_CUSTOMER_ID}" --logs-workspace-key "${LAW_KEY}" -o none

az containerapp create \
  --name "${CA_NAME}" --resource-group "${RG}" --environment "${CAE_NAME}" \
  --image "${ACR_SERVER}/myndrex-opspilot:v1" \
  --registry-server "${ACR_SERVER}" --registry-username "${ACR_USER}" --registry-password "${ACR_PASS}" \
  --target-port 8000 --ingress external --min-replicas 1 --max-replicas 2 \
  --cpu 0.5 --memory 1.0Gi --system-assigned -o none

CA_PRINCIPAL_ID="$(az containerapp show -n "${CA_NAME}" -g "${RG}" --query identity.principalId -o tsv)"
az role assignment create \
  --assignee-object-id "${CA_PRINCIPAL_ID}" --assignee-principal-type ServicePrincipal \
  --role "Key Vault Secrets User" --scope "${KV_ID}" -o none
ST_ID="$(az storage account show -n "${ST_NAME}" -g "${RG}" --query id -o tsv)"
az role assignment create \
  --assignee-object-id "${CA_PRINCIPAL_ID}" --assignee-principal-type ServicePrincipal \
  --role "Storage Blob Data Contributor" --scope "${ST_ID}" -o none

sleep 15

KV_URI="https://${KV_NAME}.vault.azure.net"
SECRET_ARGS=(
  "storage-conn=keyvaultref:${KV_URI}/secrets/storage-connection-string,identityref:system"
  "appinsights-conn=keyvaultref:${KV_URI}/secrets/appinsights-connection-string,identityref:system"
)
ENV_ARGS=(
  "APP_ENV=production"
  "AZURE_REGION=${LOCATION}"
  "AZURE_KEY_VAULT_NAME=${KV_NAME}"
  "AZURE_STORAGE_ACCOUNT_URL=https://${ST_NAME}.blob.core.windows.net"
  "AZURE_STORAGE_CONNECTION_STRING=secretref:storage-conn"
  "APPLICATIONINSIGHTS_CONNECTION_STRING=secretref:appinsights-conn"
)

if [ -n "${AZURE_AI_FOUNDRY_ENDPOINT:-}" ] && [ -n "${AZURE_AI_FOUNDRY_API_KEY:-}" ] && [ -n "${AZURE_AI_FOUNDRY_DEPLOYMENT:-}" ]; then
  SECRET_ARGS+=("foundry-api-key=keyvaultref:${KV_URI}/secrets/azure-ai-foundry-api-key,identityref:system")
  ENV_ARGS+=(
    "AZURE_AI_FOUNDRY_ENDPOINT=${AZURE_AI_FOUNDRY_ENDPOINT}"
    "AZURE_AI_FOUNDRY_DEPLOYMENT=${AZURE_AI_FOUNDRY_DEPLOYMENT}"
    "AZURE_AI_FOUNDRY_API_VERSION=${AZURE_AI_FOUNDRY_API_VERSION:-2024-10-21}"
    "AZURE_AI_FOUNDRY_API_KEY=secretref:foundry-api-key"
  )
fi
if [ -n "${DATABASE_URL_VAL}" ]; then
  SECRET_ARGS+=("database-url=keyvaultref:${KV_URI}/secrets/database-url,identityref:system")
  ENV_ARGS+=("DATABASE_URL=secretref:database-url")
fi

az containerapp secret set --name "${CA_NAME}" --resource-group "${RG}" --secrets "${SECRET_ARGS[@]}" -o none
az containerapp update --name "${CA_NAME}" --resource-group "${RG}" --set-env-vars "${ENV_ARGS[@]}" -o none

FQDN="$(az containerapp show -n "${CA_NAME}" -g "${RG}" --query properties.configuration.ingress.fqdn -o tsv)"
echo ""
echo "=========================================================="
echo "LIVE AZURE HTTPS URL: https://${FQDN}"
echo "Resource Group:       ${RG} (${LOCATION})"
echo "Key Vault:            ${KV_NAME} (Managed Identity)"
echo "Blob Storage:         ${ST_NAME} (sop-policies + audit-snapshots)"
echo "App Insights:         ${AI_NAME}"
echo "=========================================================="
