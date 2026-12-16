import React, { useEffect, useRef, useState } from "react";

const MONTH_NAMES = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

const WEEKDAY_LABELS = [
  ["S", "Sunday"],
  ["M", "Monday"],
  ["T", "Tuesday"],
  ["W", "Wednesday"],
  ["T", "Thursday"],
  ["F", "Friday"],
  ["S", "Saturday"],
];

function daysInMonth(year, month) {
  return new Date(year, month + 1, 0).getDate();
}

// Sunday-first offset: 0 = Sunday ... 6 = Saturday
function firstWeekdayOffset(year, month) {
  return new Date(year, month, 1).getDay();
}

export function parseSlashDate(dateStr) {
  const [mm, dd, yyyy] = dateStr.split("/");
  return new Date(parseInt(yyyy, 10), parseInt(mm, 10) - 1, parseInt(dd, 10));
}

export function formatSlashDate(year, month, day) {
  const mm = String(month + 1).padStart(2, "0");
  const dd = String(day).padStart(2, "0");
  return `${mm}/${dd}/${year}`;
}

export function formatShortDate(dateStr) {
  const d = parseSlashDate(dateStr);
  const dy = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const mo = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
  ];
  return `${dy[d.getDay()]} ${mo[d.getMonth()]} ${d.getDate()}`;
}

export function shiftSlashDate(dateStr, days) {
  const d = parseSlashDate(dateStr);
  d.setDate(d.getDate() + days);
  return formatSlashDate(d.getFullYear(), d.getMonth(), d.getDate());
}

export default function ScheduleCalendar({ date, today, onSelect, onClose }) {
  const selected = parseSlashDate(date);
  const todayDate = parseSlashDate(today);

  const [viewYear, setViewYear] = useState(selected.getFullYear());
  const [viewMonth, setViewMonth] = useState(selected.getMonth());
  const selectedDayRef = useRef(null);

  useEffect(() => {
    selectedDayRef.current?.focus();
  }, []);

  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const numDays = daysInMonth(viewYear, viewMonth);
  const offset = firstWeekdayOffset(viewYear, viewMonth);

  const cells = [];
  for (let i = 0; i < offset; i++) cells.push(null);
  for (let d = 1; d <= numDays; d++) cells.push(d);

  const isSelected = (d) =>
    selected.getFullYear() === viewYear &&
    selected.getMonth() === viewMonth &&
    selected.getDate() === d;

  const isToday = (d) =>
    todayDate.getFullYear() === viewYear &&
    todayDate.getMonth() === viewMonth &&
    todayDate.getDate() === d;

  const goPrevMonth = () => {
    if (viewMonth === 0) {
      setViewMonth(11);
      setViewYear(viewYear - 1);
    } else {
      setViewMonth(viewMonth - 1);
    }
  };

  const goNextMonth = () => {
    if (viewMonth === 11) {
      setViewMonth(0);
      setViewYear(viewYear + 1);
    } else {
      setViewMonth(viewMonth + 1);
    }
  };

  const pick = (d) => {
    onSelect(formatSlashDate(viewYear, viewMonth, d));
    onClose();
  };

  const pickFromPointer = (event, d) => {
    event.preventDefault();
    event.stopPropagation();
    pick(d);
  };

  const jumpToToday = (event) => {
    event.preventDefault();
    event.stopPropagation();
    onSelect(today);
    onClose();
  };

  return (
    <>
      <div className="cal-backdrop" onClick={onClose} role="presentation" />
      <div
        className="mini-calendar"
        role="dialog"
        aria-label="Choose date"
        aria-modal="false"
      >
        <div className="cal-header">
          <span className="cal-month-label" aria-live="polite">
            {MONTH_NAMES[viewMonth]} {viewYear}
          </span>
          <div className="cal-nav">
            <button
              type="button"
              className="cal-nav-btn"
              aria-label="Previous month"
              onClick={goPrevMonth}
            >
              ‹
            </button>
            <button
              type="button"
              className="cal-nav-btn"
              aria-label="Next month"
              onClick={goNextMonth}
            >
              ›
            </button>
          </div>
        </div>

        <div className="cal-weekdays" aria-hidden="true">
          {WEEKDAY_LABELS.map(([label, fullLabel]) => (
            <span key={fullLabel} title={fullLabel}>
              {label}
            </span>
          ))}
        </div>

        <div className="cal-grid" role="group" aria-label="Calendar days">
          {cells.map((d, i) =>
            d === null ? (
              <span key={i} className="cal-cell cal-cell-empty" aria-hidden="true" />
            ) : (
              <button
                key={i}
                ref={isSelected(d) ? selectedDayRef : null}
                type="button"
                className={`cal-cell${isSelected(d) ? " selected" : ""}${
                  isToday(d) && !isSelected(d) ? " is-today" : ""
                }`}
                aria-label={new Date(viewYear, viewMonth, d).toLocaleDateString(
                  "en-US",
                  { weekday: "long", month: "long", day: "numeric", year: "numeric" }
                )}
                aria-pressed={isSelected(d)}
                aria-current={isToday(d) ? "date" : undefined}
                onMouseDown={(event) => pickFromPointer(event, d)}
                onClick={(event) => pickFromPointer(event, d)}
              >
                {d}
              </button>
            )
          )}
        </div>

        <div className="cal-footer">
          <button
            type="button"
            className="cal-today-btn"
            onMouseDown={jumpToToday}
            onClick={jumpToToday}
          >
            Today
          </button>
        </div>
      </div>
    </>
  );
}
