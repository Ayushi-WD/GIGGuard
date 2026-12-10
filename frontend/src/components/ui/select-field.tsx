"use client";

import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown } from "lucide-react";

export function SelectField({
  value,
  onChange,
  options,
  placeholder = "Choose an option",
  className = "",
}: {
  value: string;
  onChange: (next: string) => void;
  options: readonly string[];
  placeholder?: string;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    function handleOutside(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    }
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleKey);
    };
  }, []);

  return (
    <div ref={containerRef} className={`relative ${className}`}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className={`flex w-full items-center justify-between rounded-2xl border bg-cream/40 px-4 py-3 text-left text-base font-medium text-ink outline-none transition duration-200 hover:border-forest/50 ${
          open
            ? "border-forest bg-paper ring-2 ring-forest/15"
            : "border-ink/15"
        }`}
      >
        <span className={value ? "text-ink" : "text-muted/70"}>
          {value || placeholder}
        </span>
        <ChevronDown
          className={`size-4 shrink-0 text-muted transition-transform duration-200 ${
            open ? "rotate-180 text-forest" : ""
          }`}
        />
      </button>

      <div
        role="listbox"
        className={`absolute left-0 right-0 z-30 mt-1.5 max-h-60 overflow-y-auto rounded-2xl border border-ink/10 bg-paper p-1.5 shadow-xl transition-all duration-150 origin-top ${
          open
            ? "pointer-events-auto scale-100 opacity-100"
            : "pointer-events-none scale-95 opacity-0"
        }`}
      >
        {options.map((opt) => {
          const selected = opt === value;
          return (
            <button
              key={opt}
              type="button"
              role="option"
              aria-selected={selected}
              onClick={() => {
                onChange(opt);
                setOpen(false);
              }}
              className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-left text-sm font-medium transition ${
                selected
                  ? "bg-forest/10 text-forest font-semibold"
                  : "text-ink hover:bg-cream/80"
              }`}
            >
              <span>{opt}</span>
              {selected && <Check className="size-4 text-forest" />}
            </button>
          );
        })}
      </div>
    </div>
  );
}
