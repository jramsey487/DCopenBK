import React, { useEffect, useMemo, useState } from "react";
import { Typography } from "@mui/material";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
} from "chart.js";
import { Bar } from "react-chartjs-2";
import { api } from "../api";
import { getTimeStr, useTournamentDays } from "../dateTime";
import { CHART_COLORS } from "../Consts";

ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip);

const CHART_START_HOUR = 6;
const MIN_CHART_END_HOUR = 30; // 6am the following calendar day.

function localDateKey(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function parseDurationHours(value) {
  if (typeof value !== "string" || !value) {
    return 0;
  }

  const parts = value.trim().split(/\s+/);
  const clock = parts[parts.length - 1].split(":").map(Number);
  if (clock.length < 2 || clock.some((part) => Number.isNaN(part))) {
    return 0;
  }

  const days = parts.length > 1 ? Number(parts[0]) : 0;
  return days * 24 + clock[0] + clock[1] / 60 + (clock[2] || 0) / 3600;
}

/**
 * Convert check-in history into one independently stacked bar per session.
 * The chart's day runs from 6am through 6am the next day, so after-midnight
 * check-ins are represented as hours 24–30 instead of disappearing.
 */
export function buildCheckinDatasets(histories, days, now = new Date()) {
  const dayIndexes = new Map(days.map((day, index) => [localDateKey(day), index]));
  const datasets = [];
  let maxHour = MIN_CHART_END_HOUR;
  let sessionIndex = 0;

  for (const history of histories || []) {
    if (!history?.start) {
      continue;
    }

    const start = new Date(history.start);
    if (Number.isNaN(start.getTime())) {
      continue;
    }

    const dayIndex = dayIndexes.get(localDateKey(start));
    if (dayIndex === undefined) {
      continue;
    }

    let durationHours;
    if (history.end) {
      const end = new Date(history.end);
      durationHours = Number.isNaN(end.getTime())
        ? 0
        : (end.getTime() - start.getTime()) / 3600000;
    } else {
      durationHours = parseDurationHours(history.duration);
      if (durationHours <= 0) {
        durationHours = (now.getTime() - start.getTime()) / 3600000;
      }
    }

    if (!Number.isFinite(durationHours) || durationHours <= 0) {
      continue;
    }

    let startHour =
      start.getHours() + start.getMinutes() / 60 + start.getSeconds() / 3600;
    if (startHour < CHART_START_HOUR) {
      startHour += 24;
    }

    const endHour = startHour + durationHours;
    maxHour = Math.max(maxHour, Math.ceil(endHour / 2) * 2);

    const offsetData = days.map((_, index) =>
      index === dayIndex ? startHour : null
    );
    const durationData = days.map((_, index) =>
      index === dayIndex ? durationHours : null
    );
    const stack = `checkin-session-${sessionIndex}`;
    const color =
      CHART_COLORS[(sessionIndex + 10) % CHART_COLORS.length] ||
      CHART_COLORS[10];

    datasets.push({
      label: `Session ${sessionIndex + 1} start`,
      data: offsetData,
      stack,
      backgroundColor: "rgba(0, 0, 0, 0)",
      borderWidth: 0,
      isOffset: true,
    });
    datasets.push({
      label: `Session ${sessionIndex + 1} · ${getTimeStr(startHour)}`,
      data: durationData,
      stack,
      backgroundColor: color,
      borderColor: color,
      borderWidth: 1,
      borderRadius: 3,
    });

    sessionIndex += 1;
  }

  return { datasets, maxHour };
}

export function CheckinHistoryChart({ pk }) {
  const [histories, setHistories] = useState([]);
  const days = useTournamentDays();

  useEffect(() => {
    let cancelled = false;
    api(`/api/get-checkins/${pk}`)
      .then((data) => {
        if (!cancelled) {
          setHistories(data);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          window.alert(error.message);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [pk]);

  const labels = days.map((day) => day.toDateString());
  const chartData = useMemo(
    () => buildCheckinDatasets(histories, days),
    [histories, days]
  );

  const options = {
    plugins: {
      title: {
        display: true,
        text: "Check-in History",
      },
      legend: {
        display: false,
      },
      tooltip: {
        filter: (context) => !context.dataset.isOffset,
        callbacks: {
          label: (context) =>
            `${context.dataset.label}: ${context.parsed.y.toFixed(2)} hours`,
        },
      },
    },
    responsive: true,
    scales: {
      x: {
        stacked: true,
      },
      y: {
        stacked: true,
        reverse: true,
        min: CHART_START_HOUR,
        max: chartData.maxHour,
        ticks: {
          callback: (value) => {
            const hour = Math.floor(value) % 24;
            return `${(hour % 12) || 12}${hour >= 12 ? "pm" : "am"}`;
          },
        },
      },
    },
  };

  return (
    <div>
      <Bar options={options} data={{ labels, datasets: chartData.datasets }} />
      <Typography variant="body2">
        Each bar represents a separate check-in session. The timeline runs
        from 6am through the following morning, so sessions after midnight and
        sessions that cross midnight remain visible.
      </Typography>
    </div>
  );
}
