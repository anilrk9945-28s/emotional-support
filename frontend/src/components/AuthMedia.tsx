import React, { useEffect, useState } from "react";
import { fetchAuthenticatedMediaUrl } from "../api/client";

interface Props {
  apiPath: string;
  className?: string;
}

export const AuthAudioPlayer: React.FC<Props> = ({ apiPath, className = "" }) => {
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let objUrl: string | null = null;
    fetchAuthenticatedMediaUrl(apiPath)
      .then((u) => {
        if (active) {
          objUrl = u;
          setUrl(u);
        } else {
          URL.revokeObjectURL(u);
        }
      })
      .catch((e) => active && setError(e.message));
    return () => {
      active = false;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [apiPath]);

  if (error) return <p className="text-xs text-rose-600">{error}</p>;
  if (!url) return <p className="text-xs text-[#536E7A]">Loading private audio...</p>;
  return <audio controls src={url} className={`w-full ${className}`} aria-label="Audio playback" />;
};

export const AuthImage: React.FC<{ apiPath: string; alt: string; className?: string }> = ({
  apiPath,
  alt,
  className = "",
}) => {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    let objUrl: string | null = null;
    fetchAuthenticatedMediaUrl(apiPath)
      .then((u) => {
        if (active) {
          objUrl = u;
          setUrl(u);
        } else {
          URL.revokeObjectURL(u);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [apiPath]);

  if (!url) return <div className={`animate-pulse bg-[#64CCC5]/15 ${className}`} aria-label={alt} />;
  return <img src={url} alt={alt} className={className} />;
};
