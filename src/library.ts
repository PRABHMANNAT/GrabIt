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
