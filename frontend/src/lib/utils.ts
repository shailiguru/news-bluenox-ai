export function scoreColor(score: number | null): string {
  if (score === null) return "text-gray-400";
  if (score >= 70) return "text-green-600";
  if (score >= 40) return "text-yellow-600";
  return "text-red-500";
}

export function scoreBgColor(score: number | null): string {
  if (score === null) return "bg-gray-100";
  if (score >= 70) return "bg-green-100";
  if (score >= 40) return "bg-yellow-100";
  return "bg-red-100";
}

export function scoreBadgeColor(score: number | null): string {
  if (score === null) return "bg-gray-100 text-gray-500";
  if (score >= 70) return "bg-green-100 text-green-700";
  if (score >= 40) return "bg-yellow-100 text-yellow-700";
  return "bg-red-100 text-red-600";
}

export function impactBadgeColor(impact: string | null): string {
  switch (impact) {
    case "Breaking":
      return "bg-red-100 text-red-700 ring-1 ring-red-300";
    case "High":
      return "bg-orange-100 text-orange-700";
    case "Medium":
      return "bg-blue-100 text-blue-700";
    case "Low":
      return "bg-gray-100 text-gray-600";
    default:
      return "bg-gray-100 text-gray-500";
  }
}

export function tierBadge(tier: number | null): { label: string; className: string } {
  switch (tier) {
    case 1:
      return { label: "T1", className: "bg-purple-100 text-purple-700" };
    case 2:
      return { label: "T2", className: "bg-indigo-100 text-indigo-600" };
    case 3:
      return { label: "T3", className: "bg-gray-100 text-gray-500" };
    default:
      return { label: "?", className: "bg-gray-100 text-gray-400" };
  }
}

export function formatDate(dateStr: string | null): string {
  if (!dateStr) return "";
  try {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffHours < 1) return "Just now";
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays === 1) return "Yesterday";
    if (diffDays < 7) return `${diffDays}d ago`;
    if (diffDays < 30) return `${Math.floor(diffDays / 7)}w ago`;
    return date.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  } catch {
    return dateStr;
  }
}

export function truncate(str: string, maxLen: number): string {
  if (str.length <= maxLen) return str;
  return str.slice(0, maxLen) + "...";
}
