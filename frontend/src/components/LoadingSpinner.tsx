import React from "react";

export const LoadingSpinner: React.FC<{ fullScreen?: boolean; label?: string }> = ({
  fullScreen = false,
  label = "Loading CareBridge AI...",
}) => {
  const inner = (
    <div className="flex flex-col items-center justify-center gap-3 p-8 text-[#176B87]">
      <div className="h-9 w-9 animate-spin rounded-full border-4 border-[#64CCC5]/40 border-t-[#176B87]" />
      <p className="text-sm font-medium text-[#536E7A]">{label}</p>
    </div>
  );
  if (fullScreen) {
    return <div className="flex min-h-screen items-center justify-center bg-[#F5FAFC]">{inner}</div>;
  }
  return inner;
};
