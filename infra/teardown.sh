#!/usr/bin/env bash
# Safely delete the MYNDREX OpsPilot Azure resource group after the interview to stop all charges.
set -euo pipefail

EXPECTED_TENANT="99fbc4c9-7d7d-4d94-97da-f09f8ba94fe0"
RG="rg-myndrex-opspilot-uaenorth"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

ACTIVE_TENANT="$(az account show --query tenantId -o tsv)"
if [ "${ACTIVE_TENANT}" != "${EXPECTED_TENANT}" ]; then
  echo "ERROR: Active tenant (${ACTIVE_TENANT}) does not match personal tenant (${EXPECTED_TENANT}). Aborting."
  exit 1
fi

echo "Deleting resource group ${RG} in tenant ${ACTIVE_TENANT}..."
az group delete --name "${RG}" --yes --no-wait
echo "Deletion initiated. Run 'az group exists -n ${RG}' to confirm removal."
