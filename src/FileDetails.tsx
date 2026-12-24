import { duration, type Job } from "./api";

import { useState } from "react";
import { Copy, Star, Archive } from "lucide-react";

function CopyButton({ text, label }: { text: string; label: string }) {
  const [status, setStatus] = useState("");
  return (
    <button
      aria-label={label}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setStatus("Copied");
        } catch {
          setStatus("Clipboard blocked");
        }
      }}
    >
      <Copy />
      <span role="status">{status || label}</span>
    </button>
  );
}

export function FileDetails({
  job,
  action,
}: {
  job: Job;
  action: (s: string) => void;
}) {
  return (
    <div className="fileDetails">
      {job.files.map(({ path, stats }) => (
        <div className="fileRecord" key={path}>
          <div className="grow min-w-0">
            <div>{path.split(/[\\/]/).pop()}</div>
            <small>
              {[
                stats?.duration && duration(stats.duration),
                stats?.video,
                stats?.audio,
                stats?.sample_rate && stats.sample_rate + " Hz",
                stats?.channels && stats.channels + " ch",
              ]
                .filter(Boolean)
                .join(" · ")}
            </small>
          </div>
          <CopyButton text={path} label="Copy path" />
        </div>
      ))}
      <div className="row wrap">
        <small className="mr-auto">
          {new Date(job.created * 1000).toLocaleString()}
        </small>
        {["done", "failed", "cancelled"].includes(job.state) && (
          <button
            aria-pressed={!!job.favorite}
            onClick={() =>
              action("library/" + job.id + "/favorite?value=" + !job.favorite)
            }
          >
            <Star fill={job.favorite ? "currentColor" : "none"} />
            {job.favorite ? "Unfavorite" : "Favorite"}
          </button>
        )}
        {job.state === "done" && (
          <button
            onClick={() =>
              action("library/" + job.id + "/archived?value=" + !job.archived)
            }
          >
            <Archive />
            {job.archived ? "Restore" : "Archive"}
          </button>
        )}
        {job.url && <CopyButton text={job.url} label="Copy source link" />}
      </div>
    </div>
  );
}
