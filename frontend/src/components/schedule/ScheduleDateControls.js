import React, { useRef, useState } from "react";

import { getToday } from "../Utils";
import ScheduleCalendar, {
  formatShortDate,
  shiftSlashDate,
} from "./ScheduleCalendar";

export default function ScheduleDateControls({ date, setDate }) {
  const [calendarOpen, setCalendarOpen] = useState(false);
  const dateButtonRef = useRef(null);

  const closeCalendar = () => {
    setCalendarOpen(false);
    dateButtonRef.current?.focus();
  };

  return (
    <div className="date-picker-wrap">
      <div className="date-group">
        <button
          type="button"
          className="date-arrow"
          aria-label="Previous day"
          onClick={() => setDate(shiftSlashDate(date, -1))}
        >
          ‹
        </button>
        <button
          ref={dateButtonRef}
          type="button"
          className="date-center"
          aria-label={`Choose date, ${formatShortDate(date)}`}
          aria-haspopup="dialog"
          aria-expanded={calendarOpen}
          onClick={() => setCalendarOpen(true)}
        >
          {formatShortDate(date)}
        </button>
        <button
          type="button"
          className="date-arrow"
          aria-label="Next day"
          onClick={() => setDate(shiftSlashDate(date, 1))}
        >
          ›
        </button>
      </div>
      {calendarOpen ? (
        <ScheduleCalendar
          date={date}
          today={getToday()}
          onSelect={setDate}
          onClose={closeCalendar}
        />
      ) : null}
    </div>
  );
}
