import { useEffect, useState, useRef } from "react";
import {
  Trash2,
  Upload,
  RefreshCw,
  Save,
  FolderOpen,
  Braces,
  Globe,
  Layers,
  MonitorPlay,
  ChevronDown,
} from "lucide-react";
import { TextField, Picker, Stepper, containers } from "./Controls";
import { api, type Settings, type Problem } from "./api";
import { Alert } from "./Preview";
export function Preferences({
  value,
  onSave,
}: {
  value: Settings;
  onSave: (s: Settings) => void;
}) {
  const [s, set] = useState(value),
    [err, warn] = useState<Problem>(),
    [saved, note] = useState("");
  const [choosing, setChoosing] = useState(false);
  useEffect(() => {
    set((draft) => ({ ...draft, folder: value.folder }));
  }, [value.folder]);
  async function browse() {
    setChoosing(true);
    warn(undefined);
    note("");
    try {
      const { folder } = await api("settings/browse", {});
      if (folder) set((draft) => ({ ...draft, folder }));
    } catch (e) {
      warn(e as Problem);
    } finally {
      setChoosing(false);
    }
  }
  const [site, domain] = useState("instagram.com"),
    [sites, sitesSet] = useState<string[]>([]);
  const [concurrency, workers] = useState(String(value.concurrency)),
    [speed, limit] = useState(String(value.limit));
  const fileRef = useRef<HTMLInputElement>(null);
  const [health, report] = useState<Record<string, string>>({}),
    [busy, run] = useState(false);
  useEffect(() => {
    api("sessions").then(sitesSet).catch(warn);
    api("health").then(report).catch(warn);
  }, []);
  const edit = (fields: Partial<Settings>) => {
    set({ ...s, ...fields });
    note("");
  };
  async function save() {
    warn(undefined);
    if (!s.folder.trim() || !s.template.trim())
      return warn({
        message: "Enter a download folder and filename template.",
      });
    if (!Number(concurrency) || !speed)
      return warn({
        message:
          "Enter the download count and speed limit. Use 0 for unlimited speed.",
      });
    try {
      onSave(
        await api(
          "settings",
          { ...s, concurrency: Number(concurrency), limit: Number(speed) },
          "PUT",
        ),
      );
      note("Settings saved for new downloads.");
    } catch (e) {
      warn(e as Problem);
    }
  }
  async function upload(file: File) {
    warn(undefined);
    note("");
    try {
      const r = await fetch(
        "/api/sessions/" + encodeURIComponent(site.trim()),
        { method: "PUT", headers: { "X-Local": "1" }, body: file },
      );
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail);
      sitesSet(data);
      note("Session imported.");
    } catch (e) {
      warn(e as Problem);
    }
  }
  async function update() {
    run(true);
    warn(undefined);
    note("");
    try {
      report(await api("engines/update", {}));
      note("Engines updated.");
    } catch (e) {
      warn(e as Problem);
    } finally {
      run(false);
    }
  }
  return (
    <div className="preferences">
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          save();
        }}
      >
        <details>
          <summary>
            <FolderOpen />
            Files and naming
            <ChevronDown />
          </summary>
          <div className="folderField">
            <TextField
              label="Download folder"
              icon={FolderOpen}
              value={s.folder}
              onChange={(folder) => edit({ folder })}
            />
            <button
              className="outline"
              type="button"
              disabled={choosing}
              onClick={browse}
            >
              <FolderOpen />
              {choosing ? "Choosing…" : "Browse"}
            </button>
          </div>
          <TextField
            label="Filename template"
            icon={Braces}
            value={s.template}
            onChange={(template) => edit({ template })}
          />
          <small>
            {"{platform} / {author} / {title} / {id} / {quality}"} · Use /
            between folders.
          </small>
        </details>
        <div className="settingsgrid">
          <Picker
            label="Default quality"
            icon={MonitorPlay}
            value={s.quality}
            onChange={(quality) => edit({ quality })}
            options={[
              {
                value: "best",
                name: "Best quality",
                detail: "Highest available resolution",
              },
              ...[4320, 2160, 1440, 1080, 720, 480, 360].map((q) => ({
                value: String(q),
                name: q + "p",
              })),
            ]}
          />
          <Picker
            label="Container"
            icon={Layers}
            value={s.mode}
            onChange={(mode) => edit({ mode })}
            options={containers}
          />
          <Stepper
            label="Simultaneous downloads"
            value={concurrency}
            min={1}
            max={6}
            onChange={(v) => {
              workers(v);
              note("");
            }}
          />
          <Stepper
            label={
              speed === "0"
                ? "Speed limit · Full speed"
                : "Speed limit · 0 is unlimited"
            }
            unit="KiB/s"
            value={speed}
            max={1000000}
            step={128}
            onChange={(v) => {
              limit(v);
              note("");
            }}
          />
        </div>
        <button className="primary" disabled={choosing}>
          <Save />
          Save settings
        </button>
      </form>
      <details>
        <summary>
          <Globe />
          Site sessions
          <ChevronDown />
        </summary>
        <p>
          Import your own Netscape cookies.txt file. Only cookies matching this
          domain are stored on this computer.
        </p>
        <div className="sessionImport">
          <TextField
            label="Site domain"
            icon={Globe}
            value={site}
            onChange={domain}
            placeholder="example.com"
          />
          <button
            type="button"
            className="outline"
            disabled={!site.trim()}
            onClick={() => fileRef.current?.click()}
          >
            <Upload /> Import cookies.txt
          </button>
          <input
            hidden
            ref={fileRef}
            type="file"
            accept=".txt"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) upload(file);
              e.target.value = "";
            }}
          />
        </div>
        {sites.map((name) => (
          <div key={name} className="row justify-between">
            {name}
            <button
              onClick={() => {
                warn(undefined);
                note("");
                api("sessions/" + name, undefined, "DELETE")
                  .then(sitesSet)
                  .catch(warn);
              }}
            >
              <Trash2 />
              Delete
            </button>
          </div>
        ))}
      </details>
      <details>
        <summary>
          <RefreshCw />
          Engine health
          <ChevronDown />
        </summary>
        {Object.entries(health).map(([name, v]) => (
          <div key={name} className="row justify-between">
            <span>{name}</span>
            <small className={v ? "success" : "warning"}>
              {v || "Missing"}
            </small>
          </div>
        ))}
        <button className="outline" disabled={busy} onClick={update}>
          <RefreshCw className={busy ? "animate-spin" : ""} />
          {busy ? "Updating…" : "Update engines"}
        </button>
      </details>
      {(err || saved) && (
        <div className="notice panel" role="status">
          {err ? <Alert error={err} /> : saved}
          <button
            onClick={() => {
              warn(undefined);
              note("");
            }}
          >
            Dismiss
          </button>
        </div>
      )}
    </div>
  );
}
