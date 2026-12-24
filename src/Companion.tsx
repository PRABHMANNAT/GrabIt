import { useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight,
  Download,
  Link2,
  ShieldCheck,
  X,
  Clipboard,
  Globe,
  ListOrdered,
  History,
  SlidersHorizontal,
  ChevronLeft,
  ChevronRight,
  BookOpen,
} from "lucide-react";
import workspace from "../docs/workspace.png";
import locationImage from "../docs/location.png";
import convert from "../docs/convert.png";
import compact from "../docs/convert-phone.png";
import historyImage from "../docs/history.png";
import locked from "../docs/locked.png";
import { NAME } from "./api";
import "@fontsource-variable/manrope";
import "./style.css";
import "./controls.css";
import "./compact.css";
import "./web.css";

document.title = NAME + " for Windows";
const repo = "https://github.com/PRABHMANNAT/GrabIt";
const local = "http://127.0.0.1:18761/";
const shortcuts = [
  { view: "queue", label: "Queue", icon: ListOrdered },
  { view: "history", label: "History", icon: History },
  { view: "settings", label: "Settings", icon: SlidersHorizontal },
];
const slides = [
  {
    image: workspace,
    title: "Preview and download",
    copy: "Choose quality and format for each link, then queue your selections together.",
  },
  {
    image: locationImage,
    title: "Choose a folder",
    copy: "Click the folder below the paste box to set where new files go. Adjust naming and speed in Settings.",
  },
  {
    image: convert,
    title: "Convert a saved file",
    copy: "In History, choose Convert to trim a clip, resize video or extract audio. Your original stays intact.",
  },
  {
    image: historyImage,
    title: "Organize your history",
    copy: "Filter by format or status, star favorites, archive records and export matching results.",
  },
  {
    image: locked,
    title: "Hide download details",
    copy: "The eye locks all three views. Refresh keeps an active unlock until its five-minute timer ends.",
  },
  {
    image: compact,
    title: "Work in a narrow window",
    copy: "The same Windows app fits a phone-width window. Select the two arrows in History to convert a copy.",
  },
];
function Guide() {
  const [index, select] = useState(0);
  const slide = slides[index];
  return (
    <section className="panel guide" aria-label="Windows app guide">
      <div className="row">
        <h2>Windows guide</h2>
        <small className="ml-auto">
          {index + 1} / {slides.length}
        </small>
        <button
          className="icon"
          aria-label="Previous screenshot"
          onClick={() => select((index + slides.length - 1) % slides.length)}
        >
          <ChevronLeft />
        </button>
        <button
          className="icon"
          aria-label="Next screenshot"
          onClick={() => select((index + 1) % slides.length)}
        >
          <ChevronRight />
        </button>
      </div>
      <a
        className="guideImage"
        href={slide.image}
        target="_blank"
        rel="noopener noreferrer"
        aria-label={"Enlarge screenshot · " + slide.title}
      >
        <img src={slide.image} alt={slide.title + " in the Windows app"} />
      </a>
      <div aria-live="polite">
        <h3>{slide.title}</h3>
        <p>{slide.copy}</p>
      </div>
      <a className="manual" href={repo + "#readme"}>
        <BookOpen />
        Full guide <ArrowUpRight />
      </a>
    </section>
  );
}
function identify(line: string) {
  if (/^@[\w.]{1,30}$/.test(line)) return "Instagram profile";
  try {
    const url = new URL(line);
    const host = url.hostname.toLowerCase();
    const is = (site: string) => host === site || host.endsWith("." + site);
    if (
      !/^https?:$/.test(url.protocol) ||
      url.username ||
      url.password ||
      url.port ||
      /^(localhost|127\.|10\.|192\.168\.|169\.254\.|0\.|\[)/.test(host)
    )
      return "";
    const path = decodeURIComponent(url.pathname).toLowerCase();
    if (/\.(exe|msi|zip|apk|scr|cmd|bat|rar|iso|dll|ps1|js|7z)$/.test(path))
      return "";
    if (is("instagram.com"))
      return (
        "Instagram " +
        (path.includes("/highlights/")
          ? "highlight"
          : path.includes("/stories/")
            ? "story"
            : path.includes("/reel")
              ? "reel"
              : path.includes("/p/")
                ? "post"
                : "profile")
      );
    if (is("youtube.com") || is("youtu.be"))
      return path.includes("/shorts/")
        ? "YouTube Short"
        : path.startsWith("/playlist")
          ? "YouTube playlist"
          : "YouTube video";
    if (is("linkedin.com")) return "LinkedIn post";
    if (
      /\.(mp4|mkv|webm|mov|mp3|m4a|wav|flac|opus|ogg|aac|mka|avi|m4v|ts|mpg|flv|jpeg|gif|avif|bmp|tiff?|jpg|png|webp|pdf)$/.test(
        path,
      )
    )
      return "Direct file";
    return host.replace(/^www\./, "");
  } catch {
    return "";
  }
}
function App() {
  const open = useRef<HTMLAnchorElement>(null);
  const [value, edit] = useState(""),
    [notice, say] = useState("");
  const lines = [
    ...new Set(
      value
        .split(/\r?\n/)
        .map((l) => l.trim())
        .filter(Boolean),
    ),
  ];
  const valid = lines.every((l) => identify(l));
  const draft = lines.join("\n");
  const href = local + (draft ? "#links=" + encodeURIComponent(draft) : "");
  return (
    <main className="glass companion">
      <header className="toolbar">
        <div className="wordmark">
          <img src="/grabit.png" alt="" />
          <strong>{NAME}</strong>
        </div>
        <nav aria-label="Open in the Windows app">
          {shortcuts.map(({ view, label, icon: Icon }) => (
            <a
              key={view}
              href={local + "#view=" + view}
              title={"Open " + label + " on this PC"}
              aria-label={"Open " + label + " on this PC"}
              target="_blank"
              rel="noopener noreferrer"
            >
              <Icon />
              <span>{label}</span>
            </a>
          ))}
        </nav>
        <a href={repo}>
          GitHub <ArrowUpRight />
        </a>
      </header>
      <div className="companionGrid">
        <div className="prepare">
          <section className="panel">
            <h1>Open links on your PC</h1>
            <p>
              Paste or drop links here. Open the Windows app to inspect them,
              choose a format and download.
            </p>
            <div className="paste">
              <Link2 />
              <textarea
                rows={Math.min(5, value.split("\n").length)}
                value={value}
                onChange={(e) => {
                  edit(e.target.value);
                  say("");
                }}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing &&
                    draft &&
                    valid
                  ) {
                    e.preventDefault();
                    open.current?.click();
                  }
                }}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const data = e.dataTransfer;
                  const links = (
                    data.getData("text/uri-list") || data.getData("text/plain")
                  )
                    .split(/\r?\n/)
                    .map((s) => s.trim())
                    .filter((s) => s && !s.startsWith("#"));
                  if (
                    data.files.length ||
                    !links.length ||
                    links.some((s) => !identify(s))
                  )
                    return say("Drop supported web links only.");
                  const combined = [...new Set([...lines, ...links])].join(
                    "\n",
                  );
                  if (combined.length > 32768)
                    return say("Split these links into smaller batches.");
                  edit(combined);
                  say("");
                }}
                placeholder="One link per line or @username"
                aria-label="Media links"
                spellCheck={false}
                wrap="off"
                maxLength={32768}
              />
              {value && (
                <button
                  className="icon"
                  aria-label="Clear links"
                  onClick={() => {
                    edit("");
                    say("");
                  }}
                >
                  <X />
                </button>
              )}
            </div>
            {lines.map((line) => (
              <div className="draft" key={line}>
                <Globe />
                <span>{identify(line) || "Unsupported link"}</span>
                <button
                  className="icon"
                  aria-label={"Remove " + line}
                  onClick={() =>
                    edit(lines.filter((l) => l !== line).join("\n"))
                  }
                >
                  <X />
                </button>
              </div>
            ))}
            <div className="handoff">
              {lines.length > 0 && (
                <button
                  className="outline"
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(draft);
                      say("Links copied.");
                    } catch {
                      say("Select the links and press Ctrl+C.");
                    }
                  }}
                >
                  <Clipboard /> Copy links
                </button>
              )}
              {valid ? (
                <a
                  className="primary"
                  target="_blank"
                  rel="noreferrer noopener"
                  ref={open}
                  href={href}
                >
                  Open {NAME}
                  <ArrowUpRight />
                </a>
              ) : (
                <span role="alert">Remove unsupported links first.</span>
              )}
            </div>
            {notice && <small role="status">{notice}</small>}
            <small>
              <ShieldCheck /> Links stay in this browser until you open the
              local app.
            </small>
          </section>
          <section className="panel start">
            <div>
              <h2>First time here?</h2>
              <p>
                Extract the ZIP, run <b>setup.bat</b> once, then{" "}
                <b>start.bat</b>. Keep the app running while you use this page.
              </p>
            </div>
            <a className="outline" href={repo + "/archive/refs/heads/main.zip"}>
              <Download /> Windows ZIP
            </a>
          </section>
        </div>
        <Guide />
      </div>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
