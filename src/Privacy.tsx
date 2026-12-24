import { useEffect, useRef, useState } from "react";
import { LockKeyhole, Eye, X } from "lucide-react";
import { api } from "./api";

export function Privacy({
  setup,
  close,
  success,
}: {
  setup: boolean;
  close: () => void;
  success: (token: string, seconds: number) => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [pin, setPin] = useState(""),
    [confirm, repeat] = useState(""),
    [issue, warn] = useState(""),
    [busy, wait] = useState(false);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  async function submit() {
    if (busy) return;
    if (pin.length < 5) return warn("Enter at least five digits.");
    if (setup && pin !== confirm) return warn("The PINs don’t match.");
    wait(true);
    try {
      const data = await api(setup ? "privacy/setup" : "privacy/unlock", {
        pin,
      });
      if (!ref.current?.open) {
        if (data.token) await api("privacy/lock", {}, "POST", data.token);
        return;
      }
      success(data.token || "", data.seconds || 0);
    } catch (e) {
      warn((e as Error).message);
      setPin("");
      repeat("");
      ref.current?.querySelector("input")?.focus();
    } finally {
      wait(false);
    }
  }
  function field(label: string, value: string, set: (s: string) => void) {
    return (
      <label className="surface">
        <LockKeyhole />
        <input
          aria-label={label}
          type="password"
          autoComplete="off"
          inputMode="numeric"
          maxLength={12}
          placeholder={label}
          value={value}
          onChange={(e) => {
            set(e.target.value.replace(/\D/g, ""));
            warn("");
          }}
        />
      </label>
    );
  }
  return (
    <dialog
      className="privacy"
      ref={ref}
      onCancel={close}
      aria-labelledby="privacy-heading"
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <div className="row justify-between">
          <h2 id="privacy-heading">
            {setup ? "Set a private PIN" : "Unlock all views"}
          </h2>
          <button
            type="button"
            className="icon"
            aria-label="Close"
            onClick={close}
          >
            <X />
          </button>
        </div>
        <p>
          {setup
            ? "Choose 5–12 digits to hide titles and thumbnails on this PC."
            : "One PIN reveals Downloads, Queue and History for five minutes. Select the eye to lock all three sooner."}
        </p>
        {field("PIN", pin, setPin)}
        {setup && field("Confirm PIN", confirm, repeat)}
        {issue && (
          <small role="alert" className="warning">
            {issue}
          </small>
        )}
        <button disabled={busy} className="primary">
          {setup ? <LockKeyhole /> : <Eye />}
          {setup ? "Set PIN and hide" : "Unlock"}
        </button>
      </form>
    </dialog>
  );
}
