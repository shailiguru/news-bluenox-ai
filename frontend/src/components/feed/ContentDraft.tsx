"use client";

import { useState } from "react";

interface Props {
  content: string;
  format: "linkedin" | "newsletter";
  onClose: () => void;
}

export default function ContentDraft({ content, format, onClose }: Props) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback for older browsers
      const textarea = document.createElement("textarea");
      textarea.value = content;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      document.body.removeChild(textarea);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const isLinkedIn = format === "linkedin";
  const borderColor = isLinkedIn ? "border-blue-200" : "border-green-200";
  const bgColor = isLinkedIn ? "bg-blue-50" : "bg-green-50";
  const labelColor = isLinkedIn ? "text-blue-700" : "text-green-700";
  const labelBg = isLinkedIn ? "bg-blue-100" : "bg-green-100";
  const label = isLinkedIn ? "LinkedIn Post" : "Newsletter Draft";

  return (
    <div className={`mt-3 rounded-lg border ${borderColor} ${bgColor} p-3`}>
      {/* Header */}
      <div className="flex items-center justify-between mb-2">
        <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${labelBg} ${labelColor}`}>
          {label}
        </span>
        <div className="flex items-center gap-2">
          <button
            onClick={handleCopy}
            className={`px-2.5 py-1 text-xs font-medium rounded-md transition-colors ${
              copied
                ? "bg-green-100 text-green-700"
                : "bg-white text-gray-700 hover:bg-gray-50 border border-gray-200"
            }`}
          >
            {copied ? "Copied!" : "Copy"}
          </button>
          <button
            onClick={onClose}
            className="px-2 py-1 text-xs text-gray-400 hover:text-gray-600"
          >
            Close
          </button>
        </div>
      </div>

      {/* Content */}
      <div className="text-xs text-gray-800 leading-relaxed whitespace-pre-wrap max-h-64 overflow-y-auto">
        {content}
      </div>
    </div>
  );
}
