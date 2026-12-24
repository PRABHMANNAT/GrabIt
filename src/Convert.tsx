import { useState } from "react";
import { Layers, Repeat2, MonitorPlay } from "lucide-react";
import { api, type Job, type Problem } from "./api";
import {
  Picker,
  Bitrate,
  ClipPresets,
  Stepper,
  Toggle,
  containers,
  audioFormats,
  imageFormats,
} from "./Controls";
import { Alert } from "./Preview";

export function formats(f: Job["files"][number]) {
  if (/\.(jpe?g|webp|png|avif|gif|bmp|tiff?)$/i.test(f.path))
    return imageFormats;
  return [
    ...(f.stats?.video ? containers.filter((c) => c.value !== "max") : []),
    ...(f.stats?.audio
      ? audioFormats.filter((c) => c.value !== "original" || f.stats?.video)
      : []),
  ];
}

export function Convert({
  job,
  index,
  token,
  close,
}: {
  job: Job;
  index: number;
  token: string;
  close: () => void;
}) {
  const file = job.files[index],
    choices = formats(file);
  const [start, setStart] = useState(""),
    [end, setEnd] = useState("");
  const [height, setHeight] = useState("best");
  const sizes = [2160, 1440, 1080, 720, 480, 360, 240, 144].filter(
    (n) => n < (file.stats?.height || 0),
  );
  const [target, setTarget] = useState(choices[0].value);
  const [rate, setRate] = useState("0"),
    [mute, setMute] = useState(false),
    [strip, setStrip] = useState(false);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState<Problem>();
  const audio = audioFormats.some((c) => c.value === target) ? target : "";
  const image = choices === imageFormats ? target : "";
  async function save() {
    if (
      !Number.isFinite(+start) ||
      !Number.isFinite(+end) ||
      (+end && +end <= +start) ||
      (file.stats?.duration && +start >= file.stats.duration)
    )
      return setError({ message: "Enter a valid clip range in seconds." });
    setBusy(true);
    try {
      await api(
        "library/" + job.id + "/convert?index=" + index,
        {
          mode: audio || image ? "max" : target,
          audio,
          quality: audio ? "best" : height,
          start: Number(start),
          end: Number(end),
          image,
          bitrate: Number(rate),
          mute: !audio && mute,
          strip_tags: strip,
        },
        "POST",
        token,
      );
      close();
    } catch (e) {
      setError(e as Problem);
      setBusy(false);
    }
  }
  return (
    <div className="conversion">
      <small>
        Save a separate copy in your download folder. The original stays
        unchanged.
      </small>
      <div className="conversionFields">
        <Picker
          label="Convert to"
          icon={Layers}
          value={target}
          options={choices}
          onChange={setTarget}
        />
        {!audio && sizes.length > 0 && (
          <Picker
            label="Output size"
            icon={MonitorPlay}
            value={height}
            onChange={setHeight}
            options={[
              { value: "best", name: "Original size" },
              ...sizes.map((n) => ({ value: String(n), name: n + "p" })),
            ]}
          />
        )}
        <Bitrate audio={audio} value={rate} onChange={setRate} />
        {!audio && file.stats?.audio && (
          <Toggle checked={mute} onChange={setMute}>
            Remove audio
          </Toggle>
        )}
        {!image && (
          <Toggle checked={strip} onChange={setStrip}>
            Remove tags and chapters
          </Toggle>
        )}
        <button className="primary" disabled={busy} onClick={save}>
          <Repeat2 />
          Convert copy
        </button>
      </div>
      {!image && (
        <details className="extras">
          <summary>
            Trim copy{" "}
            {start || end
              ? `· ${start || 0}s – ${end ? end + "s" : "end"}`
              : ""}
          </summary>
          <div className="trimFields">
            <Stepper
              decimal
              unit="sec"
              label="Start"
              value={start}
              onChange={setStart}
            />
            <Stepper
              decimal
              unit="sec"
              label="End"
              placeholder="End"
              value={end}
              onChange={setEnd}
            />
          </div>
          <ClipPresets
            duration={file.stats?.duration}
            change={(a, b) => {
              setStart(a);
              setEnd(b);
            }}
          />
        </details>
      )}
      {error && <Alert error={error} />}
    </div>
  );
}
