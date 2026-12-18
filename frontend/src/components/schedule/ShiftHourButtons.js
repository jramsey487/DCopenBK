import React, { useRef, useState } from "react";
import { api } from "../api";

export default function ShiftHourButtons({ hour, setUpdated }) {
  const [pending, setPending] = useState(false);
  const requestInFlight = useRef(false);

  const shift = async (direction) => {
    if (requestInFlight.current) {
      return;
    }

    requestInFlight.current = true;
    setPending(true);

    try {
      await api("/api/shift-schedule", {
        method: "PATCH",
        body: { direction, hour },
        invalidates: ["/api/get-schedule"],
      });
      setUpdated(true);
    } catch (error) {
      window.alert(error.message);
    } finally {
      requestInFlight.current = false;
      setPending(false);
    }
  };

  return (
    <div className="mobile-shift-btns" aria-busy={pending}>
      <button
        type="button"
        className="mobile-shift-btn"
        aria-label="Shift schedule up by 30 minutes"
        disabled={pending}
        onClick={() => shift("up")}
      >
        <svg viewBox="0 0 10 10" fill="none" aria-hidden="true">
          <path
            d="M1 6l4-4 4 4"
            stroke="currentColor"
            strokeWidth="1.3"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </button>
      <button
        type="button"
        className="mobile-shift-btn"
        aria-label="Shift schedule down by 30 minutes"
        disabled={pending}
        onClick={() => shift("down")}
      >
        <svg viewBox="0 0 10 10" fill="none" aria-hidden="true">
          <path
            d="M1 4l4 4 4-4"
            stroke="currentColor"
            strokeWidth="1.3"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </button>
    </div>
  );
}
