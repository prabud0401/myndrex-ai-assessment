import React from "react";

export const WahaLogo: React.FC<{ size?: number; dark?: boolean }> = ({ size = 32, dark = false }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 36 36"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <rect
      width="36"
      height="36"
      rx="8"
      fill={dark ? "#0F4C5C" : "#0F172A"}
    />
    <path
      d="M8 25V12L13.5 19.5L18 11L22.5 19.5L28 12V25"
      stroke="#FFFFFF"
      strokeWidth="2.4"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <rect x="8" y="27.5" width="20" height="2" rx="1" fill="#38BDF8" />
  </svg>
);
