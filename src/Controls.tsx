import { useId, useRef, type ReactNode } from "react";
import * as Select from "@radix-ui/react-select";
import {
  Check,
  SlidersHorizontal,
  Minus,
  Plus,
  ChevronDown,
  ChevronUp,
  ChevronsUpDown,
  X,
  type LucideIcon,
} from "lucide-react";

type Choice = { value: string; name: string; detail?: string };
type ValueControl = {
  label: string;
  value: string;
  onChange: (value: string) => void;
};

export const containers: Choice[] = [
  { value: "max", name: "Max quality", detail: "Keep original codecs" },
  { value: "mp4", name: "Compatible MP4", detail: "H.264 video · AAC audio" },
  {
    value: "mkv",
    name: "Matroska MKV",
    detail: "Keep original streams without trimming",
  },
  { value: "webm", name: "WebM", detail: "VP9 video · Opus audio" },
  { value: "mov", name: "QuickTime MOV", detail: "H.264 video · AAC audio" },
];

export const imageFormats: Choice[] = [
  { value: "jpg", name: "JPEG", detail: "White background" },
  { value: "png", name: "PNG", detail: "Lossless · transparency" },
  { value: "webp", name: "WebP", detail: "Compact · transparency" },
];
export const audioFormats: Choice[] = [
  { value: "opus", name: "Opus audio", detail: "Efficient compressed audio" },
  { value: "wav", name: "WAV audio", detail: "Uncompressed · 16-bit PCM" },
  {
    value: "original",
    name: "Original audio",
    detail: "Audio only · Keep source codec",
  },
  { value: "m4a", name: "M4A audio", detail: "Audio only · AAC" },
  { value: "mp3", name: "MP3 audio", detail: "Audio only · MP3" },
  { value: "flac", name: "FLAC audio", detail: "Lossless compression" },
];

export function Bitrate({
  audio,
  value,
  onChange,
}: {
  audio: string;
  value: string;
  onChange: (s: string) => void;
}) {
  return ["mp3", "m4a", "opus"].includes(audio) ? (
    <Picker
      icon={SlidersHorizontal}
      label="Audio bitrate"
      value={value}
      onChange={onChange}
      options={[0, 96, 128, 192, 256, 320].map((n) => ({
        value: String(n),
        name: n ? n + " kbps" : "Encoder default",
      }))}
    />
  ) : null;
}
export function Picker({
  label,
  value,
  onChange,
  options,
  icon: Icon,
}: ValueControl & { options: Choice[]; icon: LucideIcon }) {
  const id = useId();
  // Prefix values so the original format and no-subtitle choices can use "".
  const key = (s: string) => "choice:" + s;
  return (
    <div className="control">
      <span id={id} className="controlName">
        {label}
      </span>
      <Select.Root
        value={key(value)}
        onValueChange={(v) => onChange(v.slice(7))}
      >
        <Select.Trigger className="surface picker" aria-labelledby={id}>
          <Icon aria-hidden="true" />
          <span className="currentChoice">
            <Select.Value />
          </span>
          <Select.Icon asChild>
            <ChevronsUpDown />
          </Select.Icon>
        </Select.Trigger>
        <Select.Portal>
          <Select.Content
            className="pickerMenu"
            position="popper"
            sideOffset={6}
            collisionPadding={12}
            align="start"
            aria-label={label}
          >
            <Select.ScrollUpButton className="menuScroll">
              <ChevronUp />
            </Select.ScrollUpButton>
            <Select.Viewport className="menuViewport">
              {options.map((opt) => (
                <Select.Item
                  className="pickerOption"
                  key={opt.value}
                  value={key(opt.value)}
                  textValue={opt.name}
                >
                  <span className="choiceText">
                    <Select.ItemText>{opt.name}</Select.ItemText>
                    {opt.detail && <small>{opt.detail}</small>}
                  </span>
                  <Select.ItemIndicator className="checkedChoice">
                    <Check />
                  </Select.ItemIndicator>
                </Select.Item>
              ))}
            </Select.Viewport>
            <Select.ScrollDownButton className="menuScroll">
              <ChevronDown />
            </Select.ScrollDownButton>
          </Select.Content>
        </Select.Portal>
      </Select.Root>
    </div>
  );
}

export function TextField({
  label,
  value,
  onChange,
  icon: Icon,
  placeholder,
  search = false,
}: ValueControl & {
  icon: LucideIcon;
  placeholder?: string;
  search?: boolean;
}) {
  const ref = useRef<HTMLInputElement>(null);
  const id = useId();
  return (
    <div className="control">
      <label className={search ? "sr-only" : "controlName"} htmlFor={id}>
        {label}
      </label>
      <div className="surface textField">
        <Icon aria-hidden="true" />
        <input
          ref={ref}
          id={id}
          type="text"
          inputMode={search ? "search" : "text"}
          placeholder={placeholder}
          value={value}
          spellCheck={false}
          autoComplete="off"
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (search && e.key === "Escape") onChange("");
          }}
        />
        {value && (
          <button
            type="button"
            className="fieldClear"
            aria-label={"Clear " + label}
            onClick={() => {
              onChange("");
              ref.current?.focus();
            }}
          >
            <X />
          </button>
        )}
      </div>
    </div>
  );
}

export function Stepper({
  label,
  value,
  onChange,
  unit,
  min = 0,
  max = 604800,
  step = 1,
  placeholder = "0",
  decimal = false,
}: ValueControl & {
  unit?: string;
  min?: number;
  max?: number;
  step?: number;
  placeholder?: string;
  decimal?: boolean;
}) {
  const id = useId();
  const n = Number(value || min);
  function change(num: number) {
    onChange(String(Math.min(max, Math.max(min, Number(num.toFixed(3))))));
  }
  return (
    <div className="control">
      <label className="controlName" htmlFor={id}>
        {label}
      </label>
      <div className="surface stepper">
        <button
          type="button"
          aria-label={"Decrease " + label}
          disabled={n <= min}
          onClick={() => change(n - step)}
        >
          <Minus />
        </button>
        <input
          id={id}
          role="spinbutton"
          aria-valuemin={min}
          aria-valuemax={max}
          aria-valuenow={n}
          aria-valuetext={value ? value + " " + (unit || "") : placeholder}
          type="text"
          inputMode={decimal ? "decimal" : "numeric"}
          value={value}
          placeholder={placeholder}
          onChange={(e) => {
            const next = e.target.value.replace(",", ".");
            if (
              (decimal ? /^\d*(?:\.\d{0,3})?$/ : /^\d*$/).test(next) &&
              Number(next) <= max
            )
              onChange(next);
          }}
          onBlur={() => {
            if (value !== "") change(n);
          }}
          onFocus={(e) => e.target.select()}
          onKeyDown={(e) => {
            if (e.key === "ArrowUp" || e.key === "ArrowDown") {
              e.preventDefault();
              change(n + (e.key === "ArrowUp" ? step : -step));
            }
          }}
        />
        {unit && <span>{unit}</span>}
        <button
          type="button"
          aria-label={"Increase " + label}
          disabled={n >= max}
          onClick={() => change(n + step)}
        >
          <Plus />
        </button>
      </div>
    </div>
  );
}

export function Toggle({
  checked,
  onChange,
  children,
  hidden = false,
  box = false,
  mixed = false,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  children: ReactNode;
  hidden?: boolean;
  box?: boolean;
  mixed?: boolean;
}) {
  return (
    <button
      type="button"
      className={box ? "checkControl" : "switchControl"}
      role={box ? "checkbox" : "switch"}
      aria-checked={mixed ? "mixed" : checked}
      hidden={hidden}
      onClick={() => onChange(!checked)}
    >
      <span className="indicator" aria-hidden="true">
        {box && (mixed ? <Minus /> : checked ? <Check /> : null)}
      </span>
      <span className="toggleText">{children}</span>
    </button>
  );
}
export function ClipPresets({
  duration,
  change,
}: {
  duration?: number;
  change: (start: string, end: string) => void;
}) {
  return (
    <div className="row wrap">
      {duration && duration > 30 ? (
        <>
          <button
            type="button"
            className="outline"
            onClick={() => change("", "30")}
          >
            First 30s
          </button>
          <button
            type="button"
            className="outline"
            onClick={() => change(String(+(duration - 30).toFixed(3)), "")}
          >
            Last 30s
          </button>
        </>
      ) : null}
      <button type="button" className="outline" onClick={() => change("", "")}>
        Full length
      </button>
    </div>
  );
}
