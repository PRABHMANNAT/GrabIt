import { Selection } from "./Selection";
import { useState, useImperativeHandle, type Ref } from "react";
import {
  Download,
  Search,
  X,
  Film,
  LoaderCircle,
  CircleAlert,
  MonitorPlay,
  Layers,
  FileDown,
  Subtitles,
  ListFilter,
  ChevronDown,
  SlidersHorizontal,
} from "lucide-react";
import {
  Picker,
  Stepper,
  Toggle,
  containers,
  audioFormats,
  imageFormats,
  TextField,
  Bitrate,
  ClipPresets,
} from "./Controls";
import {
  api,
  bytes,
  duration,
  type Preview,
  type Settings,
  type Problem,
} from "./api";

export function Alert({ error }: { error: Problem }) {
  return (
    <div className="alert" role="alert">
      <CircleAlert />
      <div>
        {error.message} <span>{error.action}</span>
        {error.details && (
          <details>
            <summary>
              Show details <ChevronDown />
            </summary>
            <pre>{error.details}</pre>
          </details>
        )}
      </div>
    </div>
  );
}
export function Result({
  p,
  close,
  settings,
  inspect,
  queueRef,
}: {
  queueRef?: Ref<() => void>;
  p: Preview;
  close: () => void;
  settings?: Settings;
  inspect: (scope?: string) => void;
}) {
  const item = p.items[0],
    fs = item?.formats || [];
  const [quality, setQuality] = useState(
    fs.find((f) => String(f.height) === settings?.quality)
      ? settings!.quality
      : "best",
  );
  const [mode, setMode] = useState(settings?.mode || "max");
  const [filename, setFilename] = useState("");
  const [image, setImage] = useState("");
  const [strip, setStrip] = useState(false);
  const [mute, setMute] = useState(false);
  const [rate, setRate] = useState("0");
  const [audio, setAudio] = useState("");
  const [subtitle, setSub] = useState("");
  const [thumbnail, setThumb] = useState(false);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [selected, select] = useState(p.items.map((_, i) => i));
  const [issue, setIssue] = useState<Problem>();
  const [busy, setBusy] = useState(false);
  const [archive, setArchive] = useState(false);
  const [filter, filterBy] = useState("all");
  const multi = p.items.length > 1,
    playlist = p.type === "Playlist";
  const mediaOptions =
    (item?.engine === "video" ||
      (item?.engine === "direct" && !!item.formats)) &&
    (!multi || playlist) &&
    p.type !== "Website";
  const [query, setQuery] = useState("");
  const term = p.url ? query.trim().toLowerCase() : "";
  const filtered = p.items.flatMap((it, i) =>
    (filter === "all" || it.kind === filter) &&
    [it.title, it.author, it.kind].join(" ").toLowerCase().includes(term)
      ? [i]
      : [],
  );
  const shown = new Set(filtered);
  const chosen = selected.filter((i) => shown.has(i)).length;
  useImperativeHandle(queueRef, () => () => {
    if (!busy && selected.length && item) void add();
  });
  async function add() {
    if (!Number.isFinite(Number(start)) || !Number.isFinite(Number(end)))
      return setIssue({ message: "Enter times in seconds." });
    setBusy(true);
    try {
      await api("jobs", {
        key: p.key,
        indices: selected,
        options: {
          quality: audio || !mediaOptions ? "best" : quality,
          mode,
          audio,
          filename: p.url && (!multi || archive) ? filename : "",
          image,
          strip_tags: strip,
          mute: !audio && mute,
          bitrate: Number(rate),
          subtitle,
          thumbnail,
          start: Number(start),
          end: Number(end),
          zip: archive,
        },
      });
      close();
    } catch (e) {
      setIssue(e as Problem);
      setBusy(false);
    }
  }
  return (
    <article className="panel result">
      <button
        className="icon close"
        aria-label="Remove preview"
        onClick={close}
      >
        <X />
      </button>
      {p.loading ? (
        <div className="row">
          <LoaderCircle className="animate-spin" />
          Inspecting {p.url}
        </div>
      ) : p.problem ? (
        <>
          <Alert error={p.problem} />
          <button onClick={() => inspect()}>Try again</button>
        </>
      ) : p.type === "Profile" ? (
        <>
          <h3>{p.title}</h3>
          <div className="row wrap">
            {Object.entries({
              avatar: "Profile picture",
              stories: "Stories",
              highlights: "Highlights",
              posts: "Posts",
            }).map(([scope, title]) => (
              <button
                className="outline"
                key={scope}
                onClick={() => inspect(scope)}
              >
                {title}
              </button>
            ))}
          </div>
        </>
      ) : (
        item && (
          <>
            <div className="row head">
              {item.thumbnail ? (
                <img
                  className="poster"
                  src={item.thumbnail}
                  alt=""
                  onError={(e) => (e.currentTarget.hidden = true)}
                />
              ) : (
                <Film />
              )}
              <div className="min-w-0">
                <small>
                  {[
                    item.platform,
                    p.type || item.type,
                    duration(item.duration),
                    multi ? p.items.length + " items" : "",
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </small>
                <h3>{p.title || item.title}</h3>
                {item.author}
                {item.engine === "video" && !item.audio && fs.length > 0 && (
                  <small className="block">No audio track reported</small>
                )}
              </div>
            </div>
            {p.items.some((i) => i.duplicate) && (
              <p className="warning">
                Already in the queue or history. New files get a separate name.
              </p>
            )}
            {!multi && item.engine !== "video" && (
              <small>
                {[
                  item.kind,
                  item.width && item.height
                    ? item.width + " × " + item.height
                    : "",
                  bytes(item.size),
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </small>
            )}
            {multi && (
              <>
                {!playlist && (
                  <div className="galleryTools">
                    <Picker
                      label="Filter"
                      icon={ListFilter}
                      value={filter}
                      options={[
                        "all",
                        ...new Set(p.items.map((it) => it.kind)),
                      ].map((kind) => ({
                        value: kind,
                        name:
                          kind === "all"
                            ? "All types"
                            : kind[0].toUpperCase() + kind.slice(1),
                      }))}
                      onChange={(kind) => {
                        filterBy(kind);
                        setQuery("");
                        select(
                          p.items.flatMap((it, i) =>
                            kind === "all" || it.kind === kind ? [i] : [],
                          ),
                        );
                      }}
                    />
                    <Toggle checked={archive} onChange={setArchive}>
                      Save as ZIP
                    </Toggle>
                  </div>
                )}
                {p.url && (
                  <TextField
                    search
                    label="Search items"
                    icon={Search}
                    placeholder="Find title, author or type"
                    value={query}
                    onChange={setQuery}
                  />
                )}
                <Selection
                  total={p.items.length}
                  select={(items) => {
                    select(items);
                    setQuery("");
                    filterBy("all");
                  }}
                />
                {filtered.length ? (
                  <Toggle
                    box
                    mixed={chosen > 0 && chosen < filtered.length}
                    checked={chosen === filtered.length}
                    onChange={(on) =>
                      select(
                        [
                          ...selected.filter((i) => !shown.has(i)),
                          ...(on ? filtered : []),
                        ].sort((a, b) => a - b),
                      )
                    }
                  >
                    {term ? "Select matches" : "Select all"} ({chosen}/
                    {filtered.length})
                  </Toggle>
                ) : (
                  <small>No matching items</small>
                )}
                {selected.length > chosen && (
                  <small>
                    {selected.length - chosen} selected outside this search
                  </small>
                )}
                <div className={playlist ? "list" : "griditems"}>
                  {p.items.map((it, i) => (
                    <Toggle
                      box
                      key={i}
                      hidden={!shown.has(i)}
                      checked={selected.includes(i)}
                      onChange={(on) =>
                        select(
                          on
                            ? [...selected, i]
                            : selected.filter((n) => n !== i),
                        )
                      }
                    >
                      {it.thumbnail && (
                        <img src={it.thumbnail} loading="lazy" alt="" />
                      )}
                      <span>
                        {i + 1}. {it.title} {duration(it.duration)}
                      </span>
                      {!playlist && (
                        <small>
                          {[
                            it.kind,
                            it.width && it.height
                              ? it.width + " × " + it.height
                              : "",
                            bytes(it.size),
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                        </small>
                      )}
                    </Toggle>
                  ))}
                </div>
              </>
            )}
            {!mediaOptions &&
              selected.some((i) => p.items[i].kind === "video") && (
                <Picker
                  label="Video container"
                  icon={Layers}
                  options={containers}
                  value={mode}
                  onChange={setMode}
                />
              )}
            {mediaOptions && (
              <>
                <div className="row wrap options">
                  {!audio && item.kind === "video" && (
                    <>
                      <Picker
                        label="Quality"
                        icon={MonitorPlay}
                        value={quality}
                        onChange={setQuality}
                        options={[
                          {
                            value: "best",
                            name: "Best quality",
                            detail: fs[0]
                              ? fs[0].height + "p · Highest available"
                              : "Highest available",
                          },
                          ...fs.map((f) => ({
                            value: String(f.height),
                            name: f.height + "p",
                            detail: [
                              f.fps && f.fps + " fps",
                              f.hdr,
                              f.codec?.split(".")[0],
                              f.size ? "~" + bytes(f.size) : null,
                            ]
                              .filter(Boolean)
                              .join(" · "),
                          })),
                        ]}
                      />
                      <Picker
                        label="Container"
                        icon={Layers}
                        value={mode}
                        onChange={setMode}
                        options={containers}
                      />
                    </>
                  )}
                  {item.audio && (
                    <Picker
                      label="Download as"
                      icon={FileDown}
                      value={audio}
                      onChange={setAudio}
                      options={[
                        {
                          value: "",
                          name:
                            item.kind === "audio"
                              ? "Source file"
                              : mute
                                ? "Silent video"
                                : "Video with audio",
                        },
                        ...audioFormats,
                      ]}
                    />
                  )}
                  <Bitrate audio={audio} value={rate} onChange={setRate} />
                </div>
                {playlist && (
                  <small>
                    Choices reflect the first video. Unavailable resolutions
                    fail individually.
                  </small>
                )}
                <details className="extras">
                  <summary>
                    <SlidersHorizontal />
                    More options
                    <ChevronDown />
                  </summary>
                  <div className="trimFields">
                    <Toggle checked={strip} onChange={setStrip}>
                      Remove tags and chapters
                    </Toggle>
                    {item.audio && item.kind === "video" && !audio && (
                      <Toggle checked={mute} onChange={setMute}>
                        Remove audio
                      </Toggle>
                    )}
                    <Stepper
                      decimal
                      label="Start"
                      value={start}
                      onChange={setStart}
                      unit="sec"
                    />
                    <Stepper
                      decimal
                      label="End"
                      value={end}
                      onChange={setEnd}
                      placeholder="End"
                      unit="sec"
                    />
                    {Object.keys(item.subs).length > 0 && (
                      <Picker
                        label="Subtitles"
                        icon={Subtitles}
                        value={subtitle}
                        onChange={setSub}
                        options={[
                          { value: "", name: "None" },
                          ...Object.entries(item.subs).map(
                            ([lang, source]) => ({
                              value: lang,
                              name: lang,
                              detail:
                                source === "automatic_captions"
                                  ? "Auto-generated"
                                  : undefined,
                            }),
                          ),
                        ]}
                      />
                    )}
                    {item.thumbnail && item.engine === "video" && (
                      <Toggle checked={thumbnail} onChange={setThumb}>
                        Save thumbnail
                      </Toggle>
                    )}
                  </div>
                  <ClipPresets
                    duration={playlist ? undefined : item.duration}
                    change={(a, b) => {
                      setStart(a);
                      setEnd(b);
                    }}
                  />
                </details>
              </>
            )}
            {item.platform.includes(".") &&
              (p.type === "Website" || item.engine !== "direct") && (
                <button
                  className="outline mr-auto"
                  onClick={() => inspect("browser")}
                >
                  Scan page with Chromium
                </button>
              )}
            {selected.some((i) => p.items[i].kind === "image") && (
              <Picker
                label="Still images"
                icon={Layers}
                value={image}
                onChange={setImage}
                options={[
                  { value: "", name: "Original images" },
                  ...imageFormats,
                ]}
              />
            )}
            {p.url && (!multi || archive) && (
              <details className="extras">
                <summary>
                  <FileDown /> {filename || "File name"} <ChevronDown />
                </summary>
                <TextField
                  icon={FileDown}
                  label="Name without extension"
                  value={filename}
                  onChange={(s) => setFilename(s.slice(0, 140))}
                  placeholder="Use filename template"
                />
              </details>
            )}
            {issue && <Alert error={issue} />}
            <button
              className="primary ml-auto"
              disabled={busy || !selected.length}
              onClick={add}
            >
              <Download />
              Download{multi ? " " + selected.length : ""}
            </button>
          </>
        )
      )}
    </article>
  );
}
