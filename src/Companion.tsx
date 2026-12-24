import { useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight,
  Download,
  Link2,
  ShieldCheck,
  X,
  Clipboard,
  Globe,
} from "lucide-react";
import { NAME } from "./api";
import "@fontsource-variable/manrope";
import "./style.css";
import "./controls.css";
import "./compact.css";
import "./web.css";

document.title = NAME + " for Windows";
const repo = "https://github.com/PRABHMANNAT/GrabIt";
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
    if (/\.(mp4|mkv|webm|mov|mp3|m4a|jpg|png|webp|pdf)$/.test(path))
      return "Direct file";
    return host.replace(/^www\./, "");
  } catch {
    return "";
  }
}
function App() {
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
  const href =
    "http://127.0.0.1:18761/" +
    (draft ? "#links=" + encodeURIComponent(draft) : "");
  return (
    <main className="glass companion">
      <header className="toolbar">
        <div className="wordmark">
          <img src="/mark.svg" alt="" />
          <strong>{NAME}</strong>
        </div>
        <a href={repo}>
          GitHub <ArrowUpRight />
        </a>
      </header>
      <section className="panel">
        <h1>Open links on your PC</h1>
        <p>
          Paste a link or an Instagram username. Review quality and start
          downloads in the Windows app.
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
            placeholder="Paste one link per line"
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
              onClick={() => edit(lines.filter((l) => l !== line).join("\n"))}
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
          <ShieldCheck /> Links stay in this browser until you open the local
          app.
        </small>
      </section>
      <section className="panel start">
        <div>
          <h2>First time here?</h2>
          <p>
            Extract the ZIP, run <b>setup.bat</b> once, then <b>start.bat</b>.
            Keep the app running while you use this page.
          </p>
        </div>
        <a className="outline" href={repo + "/archive/refs/heads/main.zip"}>
          <Download /> Windows ZIP
        </a>
      </section>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
