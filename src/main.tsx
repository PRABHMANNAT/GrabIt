import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Eye,
  ArrowUpToLine,
  Archive,
  ListFilter,
  Star,
  Ellipsis,
  Repeat2,
  EyeOff,
  Clipboard,
  CornerDownLeft,
  FolderOpen,
  Search,
  History,
  Link2,
  ListVideo,
  Download,
  ArrowUpRight,
  Folder,
  Pencil,
  SlidersHorizontal,
  ChevronDown,
  X,
  CheckCircle2,
  LoaderCircle,
  Pause,
  Play,
  RotateCcw,
  File,
  ListOrdered,
} from "lucide-react";
import { Convert, formats } from "./Convert";
import { FileDetails } from "./FileDetails";
import { exportHistory, sortChoices, compareJobs } from "./library";
import { Privacy } from "./Privacy";
import {
  api,
  bytes,
  duration,
  NAME,
  type Preview,
  type Job,
  type Settings,
  type Problem,
} from "./api";
import { Preferences } from "./Preferences";
import { TextField, Picker } from "./Controls";

import { Alert, Result } from "./Preview";
import "@fontsource-variable/manrope";
import "./style.css";
import "./controls.css";
import "./compact.css";

document.title = NAME;
// A fragment can prefill links or select a view. It never starts work or unlocks a session.
const handoff = new URLSearchParams(location.hash.slice(1));
const draft = handoff.get("links")?.slice(0, 32768) || "";
const requestedView = draft ? null : handoff.get("view");
if (location.hash) window.history.replaceState(null, "", location.pathname);
type View = "Downloads" | "Queue" | "History";
const reloadKey = "privacy.reload";
function takeReload(): { tab: View; token: string } {
  const fallback = { tab: "Downloads" as const, token: "" };
  try {
    const raw = sessionStorage.getItem(reloadKey);
    sessionStorage.removeItem(reloadKey);
    const navigation = performance.getEntriesByType("navigation")[0] as
      PerformanceNavigationTiming | undefined;
    if (!raw || navigation?.type !== "reload") return fallback;
    const saved = JSON.parse(raw);
    if (
      ["Downloads", "Queue", "History"].includes(saved.tab) &&
      typeof saved.token === "string"
    )
      return saved;
  } catch {
    // Storage can be unavailable in a restricted browser.
  }
  return fallback;
}
const reload = takeReload();
function App() {
  const [tab, go] = useState<View>(
    requestedView === "history"
      ? "History"
      : requestedView === "queue"
        ? "Queue"
        : reload.tab,
  );
  const [choosing, setChoosing] = useState(false);
  const [folderSaved, setFolderSaved] = useState(false);
  useEffect(() => {
    if (!folderSaved) return;
    const timer = setTimeout(() => setFolderSaved(false), 3000);
    return () => clearTimeout(timer);
  }, [folderSaved]);
  async function chooseFolder() {
    setChoosing(true);
    setFolderSaved(false);
    warn(undefined);
    try {
      const picked = await api("settings/browse?save_location=true", {});
      if (picked.folder) {
        configure(picked);
        setFolderSaved(true);
      }
    } catch (e) {
      warn(e as Problem);
    } finally {
      setChoosing(false);
    }
  }
  const [prefs, expand] = useState(requestedView === "settings");
  const [protectedView, protect] = useState<boolean>();
  const [token, reveal] = useState("");
  const [prompt, ask] = useState(false);
  const [seconds, expire] = useState(0);
  const locked = protectedView !== false && !token;
  const eyeLabel = locked ? "Unlock all views" : "Lock all views";
  const tokenRef = useRef("");
  const leaving = useRef(false);
  function hide() {
    const old = tokenRef.current;
    tokenRef.current = "";
    reveal("");
    search("");
    showStars(false);
    showArchive(false);
    setState("");
    setFormat("");
    setFilters(false);
    setOrder("new");
    ask(false);
    if (old) {
      setJobs([]);
      api("privacy/lock", {}, "POST", old).catch(() => {});
    }
  }
  function eye() {
    if (token) hide();
    else ask(true);
  }
  function acceptReveal(key: string, ttl: number) {
    setJobs([]);
    protect(true);
    expire(ttl);
    tokenRef.current = key;
    reveal(key);
    ask(false);
  }
  useEffect(() => {
    let restore = true;
    const key = reload.token;
    reload.token = "";
    const started = performance.now();
    api("privacy", undefined, "GET", key)
      .then((s) => {
        const remaining = s.seconds - (performance.now() - started) / 1000;
        if (restore && !document.hidden && s.configured && key && remaining > 0)
          acceptReveal(key, remaining);
        else protect(s.configured);
      })
      .catch(warn);
    function onHide() {
      if (document.hidden && !leaving.current) {
        restore = false;
        hide();
      }
    }
    document.addEventListener("visibilitychange", onHide);
    return () => document.removeEventListener("visibilitychange", onHide);
  }, []);
  useEffect(() => {
    // Chromium closes the event stream before pagehide on reload.
    function beginNavigation() {
      leaving.current = true;
    }
    function onLeave(event: PageTransitionEvent) {
      if (event.persisted) {
        leaving.current = false;
        hide();
        return;
      }
      // Hand off only the short-lived token. The next document consumes it once.
      try {
        sessionStorage.setItem(
          reloadKey,
          JSON.stringify({ tab, token: tokenRef.current }),
        );
        leaving.current = true;
      } catch {
        hide();
      }
    }
    window.addEventListener("beforeunload", beginNavigation);
    window.addEventListener("pagehide", onLeave);
    return () => {
      window.removeEventListener("beforeunload", beginNavigation);
      window.removeEventListener("pagehide", onLeave);
    };
  }, [tab]);
  useEffect(() => {
    if (!token) return;
    const timer = setTimeout(hide, seconds * 1000);
    return () => clearTimeout(timer);
  }, [token, seconds]);
  const [jobs, setJobs] = useState<Job[]>([]),
    [online, connect] = useState(false);
  const [settings, configure] = useState<Settings>();
  const [links, input] = useState(draft),
    [previews, show] = useState<Preview[]>([]),
    [issue, warn] = useState<Problem>();
  const submissions = useRef(new Map<string, () => void>());
  const box = useRef<HTMLTextAreaElement>(null);
  const inputPage = tab === "Downloads";
  const current = jobs
    .filter((j) => !["done", "cancelled"].includes(j.state))
    .sort((a, b) =>
      a.state === "queued" && b.state === "queued"
        ? b.priority - a.priority || a.created - b.created
        : Number(a.state === "queued") - Number(b.state === "queued"),
    );
  const recent = jobs.filter(
    (j) =>
      !j.archived && j.state === "done" && Date.now() / 1000 - j.created < 3600,
  );
  const [archived, showArchive] = useState(false);
  const [order, setOrder] = useState("new");
  const [format, setFormat] = useState("");
  const fileType = (f: Job["files"][number]) =>
    f.path.split(".").pop()!.toUpperCase();
  const [state, setState] = useState("");
  const [filters, setFilters] = useState(false);
  const [stars, showStars] = useState(false);
  const [query, search] = useState("");
  const visible =
    tab === "Queue"
      ? [...current, ...recent]
      : tab === "History"
        ? jobs
            .filter(
              (j) =>
                !!j.archived === (!locked && archived) &&
                (locked ||
                  !format ||
                  j.files.some((f) => fileType(f) === format)) &&
                (locked || !state || j.state === state) &&
                (locked || !stars || j.favorite) &&
                (j.platform + " " + j.title + " " + j.url + " " + j.state)
                  .toLowerCase()
                  .includes(query.toLowerCase()),
            )
            .sort(compareJobs(locked ? "new" : order))
        : [...current, ...recent.slice(0, 3)];
  useEffect(() => {
    let active = true;
    let seq = 0;
    const s = new EventSource("/api/jobs/events");
    s.onmessage = async (e) => {
      connect(true);
      if (!token) return setJobs(JSON.parse(e.data));
      const n = ++seq;
      try {
        const data = await api("jobs", undefined, "GET", token);
        if (active && seq === n && token === tokenRef.current) {
          if (data.some((j: Job) => !j.url)) hide();
          else setJobs(data);
        }
      } catch {
        if (active && !leaving.current) hide();
      }
    };
    s.onopen = () => connect(true);
    s.onerror = () => {
      connect(false);
      if (active && token && !leaving.current) hide();
    };
    return () => {
      active = false;
      s.close();
    };
  }, [token, protectedView]);
  useEffect(() => {
    api("settings").then(configure).catch(warn);
  }, []);
  useEffect(() => {
    box.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [tab]);
  function nav(i: View) {
    search("");
    expand(false);
    go(i);
    warn(undefined);
  }
  async function inspect(url: string, scope = "") {
    const pending = { url, items: [], key: crypto.randomUUID(), loading: true };
    show((prev) => [...prev.filter((p) => p.url !== url), pending]);
    let result;
    try {
      result = await api("inspect", { url, scope });
    } catch (e) {
      result = { ...pending, loading: false, problem: e as Problem };
    }
    show((prev) => prev.map((p) => (p === pending ? result : p)));
  }
  async function submit(value = links) {
    const urls = [
      ...new Set(
        value
          .split(/\r?\n/)
          .map((x) => x.trim())
          .filter(Boolean),
      ),
    ];
    if (!urls.length) {
      warn({ message: "Paste a link first." });
      box.current?.focus();
      return;
    }
    warn(undefined);
    input("");
    for (const url of urls) await inspect(url);
  }
  async function paste() {
    try {
      submit(await navigator.clipboard.readText());
    } catch {
      box.current?.focus();
      warn({ message: "Use Ctrl + V in the link box to paste." });
    }
  }
  function action(path: string) {
    warn(undefined);
    api(path, {}, "POST", token).catch(warn);
  }
  function destination(text: View, icon: React.ReactNode) {
    return (
      <button
        aria-label={text}
        aria-current={tab === text ? "page" : undefined}
        onClick={() => nav(text)}
      >
        {icon}
        <span className="tip">{text}</span>
        {text === "Queue" && current.length > 0 && <b>{current.length}</b>}
      </button>
    );
  }
  return (
    <>
      <a href="#main" className="skip">
        Skip to downloads
      </a>
      <div className="glass">
        <header className="toolbar">
          <div className="wordmark">
            <img src="/grabit.png" alt="" />
            <strong>{NAME}</strong>
            <i
              className={online ? "up" : ""}
              role="img"
              aria-label={online ? "Connected" : "Connecting"}
              data-tip={online ? "Connected" : "Connecting…"}
            />
          </div>
          <nav aria-label="Main">
            {destination("Downloads", <Download />)}
            {destination("Queue", <ListOrdered />)}
            {destination("History", <History />)}
            <button
              className="eye"
              aria-label={eyeLabel}
              disabled={protectedView === undefined}
              onClick={eye}
            >
              {locked ? <EyeOff /> : <Eye />}
              <span className="tip">{eyeLabel}</span>
            </button>
          </nav>
          <button
            aria-label="Open download folder"
            data-tip={locked ? "Unlock to open folder" : "Open download folder"}
            className="folderButton"
            onClick={() => (locked ? eye() : action("folder"))}
          >
            <FolderOpen />
            <span>Open folder</span>
          </button>
        </header>
        {prompt && (
          <Privacy
            setup={!protectedView}
            close={() => ask(false)}
            success={acceptReveal}
          />
        )}
        <main id="main">
          <div
            className={inputPage ? "workspace split" : "workspace"}
            data-enter=""
          >
            {inputPage && (
              <div
                className={previews.length ? "composer inspecting" : "composer"}
              >
                <section className="panel form">
                  <h1>New download</h1>
                  <div
                    className="paste"
                    onDragOver={(e) => {
                      e.preventDefault();
                      e.dataTransfer.dropEffect = "copy";
                    }}
                    onDrop={(e) => {
                      e.preventDefault();
                      const data = e.dataTransfer;
                      const urls = (
                        data.getData("text/uri-list") ||
                        data.getData("text/plain")
                      )
                        .split(/\r?\n/)
                        .map((s) => s.trim())
                        .filter((s) => s && !s.startsWith("#"));
                      if (
                        data.files.length ||
                        !urls.length ||
                        urls.some((s) => !/^https?:\/\//i.test(s))
                      )
                        return warn({
                          message: "Drop HTTP or HTTPS links only.",
                        });
                      submit(urls.join("\n"));
                    }}
                  >
                    <div className="flex gap-3 items-start">
                      <Link2 className="mt-1" />
                      <textarea
                        id="media-links"
                        aria-label="Media links"
                        ref={box}
                        rows={Math.min(4, links.split("\n").length)}
                        wrap="off"
                        placeholder="Paste or drop a link, or enter @username"
                        value={links}
                        onChange={(e) => input(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" && !e.shiftKey) {
                            e.preventDefault();
                            if (!links && previews.length === 1)
                              document
                                .querySelector<HTMLButtonElement>(
                                  ".result .primary",
                                )
                                ?.click();
                            else submit();
                          }
                        }}
                        onPaste={(e) => {
                          const val = e.clipboardData.getData("text");
                          if (val.trim()) {
                            e.preventDefault();
                            submit(val);
                          }
                        }}
                      />
                    </div>
                    <div className="row justify-between">
                      <button
                        className="clipboard"
                        data-tip="Paste from clipboard"
                        aria-label="Paste from clipboard"
                        onClick={paste}
                      >
                        <Clipboard />
                      </button>
                      <button
                        className="primary"
                        aria-label={
                          links.includes("\n")
                            ? "Inspect links"
                            : "Inspect link"
                        }
                        disabled={!links && previews.some((p) => p.loading)}
                        onClick={() => submit()}
                      >
                        {!links && previews.some((p) => p.loading)
                          ? "Inspecting…"
                          : links.includes("\n")
                            ? "Inspect links"
                            : "Inspect link"}
                        <CornerDownLeft />
                      </button>
                    </div>
                  </div>
                  <label className="sr-only" htmlFor="media-links">
                    Paste one link per line to inspect automatically.
                  </label>
                  {settings && (
                    <>
                      <div className="destinationRow">
                        <button
                          type="button"
                          className="defaults destinationButton"
                          title={
                            "Change download location · " + settings.folder
                          }
                          aria-label="Change download location"
                          disabled={choosing}
                          onClick={chooseFolder}
                        >
                          {choosing ? (
                            <LoaderCircle className="animate-spin" />
                          ) : (
                            <Folder />
                          )}
                          <span className="location">
                            {choosing
                              ? "Choosing folder…"
                              : settings.folder
                                  .split(/[\\/]/)
                                  .filter(Boolean)
                                  .slice(-2)
                                  .join(" / ")}
                          </span>
                          <Pencil className="editLocation" />
                        </button>
                        <button
                          className="defaults"
                          aria-expanded={prefs}
                          aria-label="Download settings"
                          onClick={() => expand(!prefs)}
                        >
                          <span className="defaultQuality">
                            {settings.quality === "best"
                              ? "Best quality"
                              : settings.quality + "p"}
                          </span>
                          <SlidersHorizontal className="adjust" />
                          <ChevronDown />
                        </button>
                      </div>
                      {folderSaved && (
                        <small role="status" className="locationSaved">
                          Location saved for new downloads.
                        </small>
                      )}
                      {prefs && (
                        <Preferences value={settings} onSave={configure} />
                      )}
                    </>
                  )}
                </section>
                {previews.filter((p) => p.items.length > 0).length > 1 && (
                  <div className="row wrap justify-between">
                    <button className="outline" onClick={() => show([])}>
                      Clear previews
                    </button>
                    <button
                      className="primary"
                      disabled={previews.some((p) => p.loading)}
                      onClick={() => {
                        for (const p of previews)
                          submissions.current.get(p.key)?.();
                      }}
                    >
                      <Download />
                      Queue all selected
                    </button>
                  </div>
                )}
                {previews.map((p) => (
                  <Result
                    key={p.key}
                    queueRef={(submit) => {
                      if (submit) submissions.current.set(p.key, submit);
                      else submissions.current.delete(p.key);
                    }}
                    p={
                      locked
                        ? {
                            ...p,
                            url: "",
                            problem: p.problem
                              ? { ...p.problem, details: undefined }
                              : undefined,
                            title:
                              p.type === "Profile"
                                ? "Instagram profile"
                                : undefined,
                            items: p.items.map((it, i) => ({
                              ...it,
                              title: "Hidden item " + (i + 1),
                              author: "",
                              thumbnail: undefined,
                            })),
                          }
                        : p
                    }
                    settings={settings}
                    inspect={(scope) => inspect(p.url, scope)}
                    close={() => show((prev) => prev.filter((x) => x !== p))}
                  />
                ))}
                {issue && <Alert error={issue} />}
              </div>
            )}
            <section className="panel library">
              {!inputPage && (
                <div className="row wrap">
                  <h1 className="mr-auto">{tab}</h1>
                  {tab === "Queue" && (
                    <>
                      {current.some((j) =>
                        ["queued", "merging", "downloading"].includes(j.state),
                      ) && (
                        <button
                          className="outline"
                          onClick={() => action("queue/pause")}
                        >
                          <Pause />
                          Pause all
                        </button>
                      )}
                      {current.some((j) => j.state === "failed") && (
                        <button
                          className="outline"
                          onClick={() => action("queue/retry")}
                        >
                          <RotateCcw />
                          Retry failed
                        </button>
                      )}
                      {current.some((j) => j.state === "paused") && (
                        <button
                          className="outline"
                          onClick={() => action("queue/resume")}
                        >
                          <Play />
                          Resume all
                        </button>
                      )}
                    </>
                  )}
                </div>
              )}
              {!inputPage && issue && <Alert error={issue} />}
              {inputPage && (
                <div className="queueTitle">
                  <h2>Download queue</h2>
                  <button
                    className="icon outline"
                    onClick={() => nav("Queue")}
                    aria-label="View queue"
                    data-tip="View queue"
                  >
                    <ArrowUpRight />
                  </button>
                </div>
              )}
              {tab === "History" && !locked && (
                <>
                  <div className="historySearch">
                    <TextField
                      search
                      icon={Search}
                      label="Search history"
                      placeholder="Search history"
                      value={query}
                      onChange={search}
                    />
                    <button
                      className="icon"
                      aria-label="Favorites only"
                      aria-pressed={stars}
                      title="Favorites only"
                      onClick={() => showStars(!stars)}
                    >
                      <Star fill={stars ? "currentColor" : "none"} />
                    </button>
                    <button
                      className="icon"
                      aria-label="History filters"
                      aria-expanded={filters}
                      data-active={!!state || !!format || archived}
                      onClick={() => setFilters(!filters)}
                    >
                      <ListFilter />
                    </button>
                  </div>
                  {archived && !filters && (
                    <button
                      className="outline mr-auto"
                      onClick={() => showArchive(false)}
                    >
                      <Archive />
                      Back to history
                    </button>
                  )}
                  {filters && (
                    <div className="historyFilters">
                      <Picker
                        label="Status"
                        icon={ListFilter}
                        value={state}
                        onChange={setState}
                        options={[
                          "",
                          ...new Set([...jobs.map((j) => j.state), state]),
                        ]
                          .filter((v, i) => !i || v)
                          .map((value) => ({
                            value,
                            name: value
                              ? value[0].toUpperCase() + value.slice(1)
                              : "All statuses",
                          }))}
                      />
                      <Picker
                        label="File type"
                        icon={File}
                        value={format}
                        onChange={setFormat}
                        options={[
                          ...new Set([
                            "",
                            format,
                            ...jobs.flatMap((j) => j.files.map(fileType)),
                          ]),
                        ]
                          .sort()
                          .map((value) => ({
                            value,
                            name: value || "All formats",
                          }))}
                      />
                      <Picker
                        label="Sort by"
                        icon={ListOrdered}
                        value={order}
                        onChange={setOrder}
                        options={sortChoices}
                      />
                      <button
                        className="outline"
                        disabled={!visible.length}
                        onClick={() => exportHistory(visible)}
                      >
                        <Download />
                        Export JSON
                      </button>
                      <button
                        className="outline"
                        aria-pressed={archived}
                        onClick={() => showArchive(!archived)}
                      >
                        <Archive />
                        {archived ? "Back to history" : "View archive"}
                      </button>
                      <small>
                        {visible.length} of {jobs.length}
                      </small>
                    </div>
                  )}
                </>
              )}
              {!visible.length ? (
                <div className="empty">
                  <img src="/tray.svg" alt="" />
                  <h3>
                    {tab === "History"
                      ? archived && !locked
                        ? "No matching archived downloads"
                        : query || stars || state || format
                          ? "No matching downloads"
                          : "No downloads yet"
                      : "Your queue is empty"}
                  </h3>
                  {!inputPage && (
                    <p>
                      {tab === "History"
                        ? "Completed downloads will appear here."
                        : "Paste a link in Downloads to get started."}
                    </p>
                  )}
                </div>
              ) : (
                visible.map((j) => (
                  <JobRow
                    key={j.id + (locked ? "-hidden" : "-visible")}
                    j={
                      locked
                        ? {
                            ...j,
                            title: "Hidden download",
                            files: [],
                            url: "",
                            error: j.error
                              ? { message: "Unlock to see the error." }
                              : undefined,
                          }
                        : j
                    }
                    token={token}
                    canPrioritize={
                      tab === "Queue" &&
                      j.state === "queued" &&
                      current.find((q) => q.state === "queued") !== j
                    }
                    action={action}
                    again={
                      !locked && tab === "History"
                        ? () => {
                            nav("Downloads");
                            inspect(j.url);
                          }
                        : undefined
                    }
                  />
                ))
              )}
            </section>
          </div>
        </main>
      </div>
    </>
  );
}
function JobRow({
  j,
  action,
  again,
  token,
  canPrioritize,
}: {
  canPrioritize: boolean;
  token: string;
  j: Job;
  action: (s: string) => void;
  again?: () => void;
}) {
  const [details, showDetails] = useState(false);
  const [convert, setConvert] = useState(-1);
  const { state: s } = j,
    running = ["downloading", "merging", "verifying"].includes(s);
  const cmd = (name: string) => action("jobs/" + j.id + "/" + name);
  const fileInfo = (f: Job["files"][number]) => {
    const stats = f.stats;
    return [
      stats?.height && `${stats.width} × ${stats.height}`,
      stats?.height && (stats.audio || "No audio"),
      f.path.split(".").pop()?.toUpperCase(),
      bytes(f.size || 0),
    ]
      .filter(Boolean)
      .join(" · ");
  };
  const fileActions = (index: number) => (
    <>
      {again && formats(j.files[index]).length > 0 && (
        <button
          className="convertAction"
          aria-label="Convert"
          title="Convert"
          aria-expanded={convert === index}
          onClick={() => setConvert(convert === index ? -1 : index)}
        >
          <Repeat2 />
          <span>Convert</span>
        </button>
      )}
      <button onClick={() => cmd("open?index=" + index)}>
        <File /> Open file
      </button>
      <button onClick={() => cmd("folder?index=" + index)}>
        <FolderOpen /> Open folder
      </button>
    </>
  );
  return (
    <article className={again ? "panel job historyRow" : "panel job"}>
      <div className="row">
        {again && j.favorite ? (
          <Star className="starred" fill="currentColor" />
        ) : s === "done" ? (
          <CheckCircle2 className="success" />
        ) : running ? (
          <LoaderCircle className="animate-spin" />
        ) : (
          <ListVideo />
        )}
        <div className="grow min-w-0">
          <h3>{j.title}</h3>
          <small className="jobInfo">
            {[
              j.platform,
              j.conversion
                ? "Convert · " + j.conversion.toUpperCase()
                : j.quality === "best"
                  ? "Best quality"
                  : Number(j.quality)
                    ? j.quality + "p"
                    : j.quality,
              s === "merging" && j.conversion ? "converting" : s,
              running && Math.floor(j.percent) + "%",
              j.speed ? bytes(j.speed) + "/s" : "",
              j.eta ? "ETA " + duration(j.eta) : "",
            ]
              .filter(Boolean)
              .join(" · ")}
            {again && j.files[0] && <span>{fileInfo(j.files[0])}</span>}
            {again && (
              <time dateTime={new Date(j.created * 1000).toISOString()}>
                {new Date(j.created * 1000).toLocaleString()}
              </time>
            )}
          </small>
        </div>
        {canPrioritize && (
          <button
            className="icon"
            title="Move to front"
            aria-label="Move to front"
            onClick={() => cmd("first")}
          >
            <ArrowUpToLine />
          </button>
        )}
        {["downloading", "merging", "queued"].includes(s) && (
          <button
            className="icon"
            aria-label="Pause"
            onClick={() => cmd("pause")}
          >
            <Pause />
          </button>
        )}
        {s === "paused" && (
          <button
            className="icon"
            aria-label="Resume"
            onClick={() => cmd("resume")}
          >
            <Play />
          </button>
        )}
        {["cancelled", "failed"].includes(s) && (
          <button aria-label="Retry" onClick={() => cmd("retry")}>
            <RotateCcw />
            Retry
          </button>
        )}
        {["paused", "downloading", "merging", "queued", "failed"].includes(
          s,
        ) && (
          <button
            className="icon"
            aria-label="Cancel"
            onClick={() => cmd("cancel")}
          >
            <X />
          </button>
        )}
      </div>
      {again && (
        <div className="historyActions">
          <button onClick={again}>
            <RotateCcw />
            Re-download
          </button>
          {j.files[0] && fileActions(0)}
          <button
            className="moreAction"
            aria-label="File details"
            title="File details"
            aria-expanded={details}
            onClick={() => showDetails(!details)}
          >
            <Ellipsis />
          </button>
        </div>
      )}
      {(running || s === "paused") && (
        <div
          className="transferMeter"
          role="progressbar"
          aria-label="Download progress"
          aria-valuenow={Math.floor(j.percent)}
        >
          <span style={{ width: j.percent + "%" }} />
        </div>
      )}
      {j.error && <Alert error={j.error} />}
      {j.files.map((f, i) =>
        again && i === 0 ? null : (
          <div key={i} className="row wrap extraFile">
            <small className="mr-auto">{fileInfo(f)}</small>
            {fileActions(i)}
          </div>
        ),
      )}
      {again && details && <FileDetails job={j} action={action} />}
      {again && j.files[convert] && (
        <Convert
          key={convert}
          job={j}
          token={token}
          index={convert}
          close={() => setConvert(-1)}
        />
      )}
    </article>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
