import { useState, useEffect } from "react";
import {
  Waves,
  Settings2,
  Maximize,
  Minimize,
  Sun,
  Camera,
  CircleDot as Bubbles,
  Pause,
  Play,
  Scan,
  Hand,
  RotateCcw,
  Orbit,
} from "lucide-react";
import { useTank, set } from "./tank";
export function UI({ dev = false }) {
  const s = useTank(),
    [panel, open] = useState(""),
    [full, fullscreen] = useState(false);
  useEffect(() => {
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        set({ relax: false, feeding: false, follow: -1 });
        open("");
      }
    };
    const change = () => fullscreen(!!document.fullscreenElement);
    document.addEventListener("keydown", escape);
    document.addEventListener("fullscreenchange", change);
    return () => {
      document.removeEventListener("keydown", escape);
      document.removeEventListener("fullscreenchange", change);
    };
  }, []);
  if (s.relax) return null;
  const toggle = (id: string) => open(panel === id ? "" : id);
  const reset = () => {
    set({ reset: s.reset + 1, auto: false, feeding: false, follow: -1 });
    open("");
  };
  return (
    <>
      <header>
        <Waves size={31} />
        <div>
          AquaStudio<small>MOSS VALLEY</small>
        </div>
        <span style={{ flex: 1 }} />
        {dev && <small id="fps" />}
        <button title="Settings" onClick={() => toggle("Settings")}>
          <Settings2 />
        </button>
        <button
          title="Fullscreen"
          onClick={() =>
            full
              ? document.exitFullscreen()
              : document.documentElement.requestFullscreen()
          }
        >
          {full ? <Minimize /> : <Maximize />}
        </button>
      </header>
      <footer>
        {panel && (
          <aside>
            <strong>{panel}</strong>
            {panel === "Settings" ? (
              <label>
                Graphics
                <select
                  value={s.quality}
                  onChange={(e) => set({ quality: +e.target.value })}
                >
                  <option value="0">Low</option>
                  <option value="1">Medium</option>
                  <option value="2">High</option>
                </select>
              </label>
            ) : panel === "Lighting" ? (
              <>
                <button onClick={() => set({ light: !s.light })}>
                  <Sun />
                  Turn {s.light ? "off" : "on"}
                </button>
                <input
                  aria-label="Intensity"
                  type="range"
                  min=".1"
                  max="2"
                  step=".05"
                  value={s.power}
                  onChange={(e) => set({ power: +e.target.value, light: true })}
                />
              </>
            ) : (
              <>
                <button onClick={reset}>
                  <RotateCcw />
                  Reset view
                </button>
                <button onClick={() => set({ auto: !s.auto, follow: -1 })}>
                  <Orbit />
                  {s.auto ? "Stop" : "Start"} orbit
                </button>
                Click a fish to follow
              </>
            )}
          </aside>
        )}
        {!panel && s.feeding && <aside>Tap the water surface to feed</aside>}
        {!panel && s.follow >= 0 && (
          <button onClick={reset}>Stop following</button>
        )}
        <nav>
          {(
            [
              [
                "Feed",
                Hand,
                s.feeding,
                () => {
                  open("");
                  set({
                    feeding: !s.feeding,
                    paused: false,
                    follow: -1,
                    auto: false,
                  });
                },
              ],
              ["Lighting", Sun, panel === "Lighting", () => toggle("Lighting")],
              ["Camera", Camera, panel === "Camera", () => toggle("Camera")],
              [
                "Bubbles",
                Bubbles,
                s.bubbles,
                () => set({ bubbles: !s.bubbles }),
              ],
              [
                s.paused ? "Resume" : "Pause",
                s.paused ? Play : Pause,
                s.paused,
                () => set({ paused: !s.paused }),
              ],
              [
                "Relax",
                Scan,
                false,
                () => {
                  open("");
                  set({ relax: true, feeding: false });
                },
              ],
            ] as const
          ).map(([title, Icon, active, action]) => (
            <button
              title={title}
              key={title}
              aria-pressed={active}
              onClick={action}
            >
              <Icon />
              {title}
            </button>
          ))}
        </nav>
      </footer>
      {!s.ready && (
        <section>
          <Waves size={50} />
          AquaStudio
          <progress />
        </section>
      )}
    </>
  );
}
