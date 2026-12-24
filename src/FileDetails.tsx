import { duration, type Job } from "./api";

export function FileDetails({ job }: { job: Job }) {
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
        </div>
      ))}
      <small>{new Date(job.created * 1000).toLocaleString()}</small>
    </div>
  );
}
