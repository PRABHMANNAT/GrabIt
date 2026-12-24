export const NAME = "GrabIt";
export async function api(
  path: string,
  body?: unknown,
  method = body === undefined ? "GET" : "POST",
  token = "",
) {
  const res = await fetch("/api/" + path, {
    method,
    headers: {
      ...(token ? { "X-Reveal": token } : {}),
      "X-Local": "1",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok)
    throw data?.message
      ? data
      : new Error(
          typeof data?.detail === "string"
            ? data.detail
            : "The request failed. Check the app window.",
        );
  return data;
}
export type Problem = { message: string; action?: string; details?: string };
export type Format = {
  height: number;
  width: number;
  codec: string;
  fps: number;
  hdr: string;
  size: number;
};
export type Item = {
  title: string;
  platform: string;
  author: string;
  duration: number;
  kind: string;
  type: string;
  formats: Format[];
  thumbnail?: string;
  audio: boolean;
  subs: Record<string, string>;
  duplicate: boolean;
  engine: string;
  width: number;
  height: number;
  size: number;
};
export type Preview = {
  items: Item[];
  type?: string;
  title?: string;
  key: string;
  url: string;
  problem?: Problem;
  loading?: boolean;
};
export type Job = {
  id: string;
  state: string;
  priority: number;
  archived?: boolean;
  favorite?: boolean;
  conversion?: string;
  percent: number;
  speed: number;
  eta: number;
  title: string;
  url: string;
  quality: string;
  platform: string;
  created: number;
  files: {
    path: string;
    size?: number;
    stats?: {
      height: number;
      width: number;
      video?: string;
      duration?: number;
      channels?: number;
      sample_rate?: string;
      audio: string;
    };
  }[];
  error?: Problem;
};
export type Settings = {
  quality: string;
  mode: string;
  template: string;
  folder: string;
  limit: number;
  concurrency: number;
};
export const bytes = (n: number) =>
  !n
    ? ""
    : n >= 1048576
      ? (n / 1048576).toFixed(1) + " MB"
      : Math.ceil(n / 1024) + " KB";
export const duration = (s: number) =>
  s ? new Date(s * 1000).toISOString().slice(s >= 3600 ? 11 : 14, 19) : "";
