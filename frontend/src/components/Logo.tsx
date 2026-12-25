import React from "react";

export const Logo: React.FC<{ compact?: boolean; light?: boolean }> = ({ compact = false, light = false }) => {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <div className="relative flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-[#176B87] to-[#64CCC5] shadow-sm">
        <svg viewBox="0 0 36 36" className="h-6 w-6" fill="none" aria-hidden="true">
          <path
            d="M7 22C10.5 14 25.5 14 29 22"
            stroke="white"
            strokeWidth="2.8"
            strokeLinecap="round"
          />
          <path
            d="M18 11.2C16.9 9.5 14.3 9.7 14.3 11.8C14.3 13.7 18 16.2 18 16.2C18 16.2 21.7 13.7 21.7 11.8C21.7 9.7 19.1 9.5 18 11.2Z"
            fill="#FFB86B"
          />
          <circle cx="9.5" cy="24" r="2.2" fill="white" />
          <circle cx="26.5" cy="24" r="2.2" fill="white" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <span className={`block text-lg font-extrabold tracking-tight ${light ? "text-white" : "text-[#18323D]"}`}>
            CareBridge <span className={light ? "text-[#DAFFFB]" : "text-[#176B87]"}>AI</span>
          </span>
          <span className={`block text-[10px] font-medium tracking-wide ${light ? "text-white/75" : "text-[#536E7A]"}`}>
            Family Voice & Care
          </span>
        </div>
      )}
    </div>
  );
};
