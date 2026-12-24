import type { Job } from "./api";

export const sortChoices = [
  { value: "new", name: "Newest first" },
  { value: "old", name: "Oldest first" },
  { value: "size", name: "Largest first" },
  { value: "title", name: "Title A–Z" },
];
function size(job: Job) {
  return job.files.reduce((n, f) => n + (f.size || 0), 0);
}
export function compareJobs(order: string) {
  return (a: Job, b: Job) => {
    if (order === "size") return size(b) - size(a);
    if (order === "title")
      return a.title.localeCompare(b.title, undefined, { numeric: true });
    return order === "old" ? a.created - b.created : b.created - a.created;
  };
}
export function exportHistory(jobs: Job[]) {
  const records = jobs.map(
    ({ title, platform, state, quality, created, conversion, files }) => ({
      title,
      platform,
      state,
      quality,
      conversion,
      created: new Date(created * 1000).toISOString(),
      files: files.map(({ path, size, stats }) => ({
        extension: path.split(".").pop(),
        size,
        stats,
      })),
    }),
  );
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(records, null, 2)], { type: "application/json" }),
  );
  link.download =
    "download-history-" + new Date().toISOString().slice(0, 10) + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}
