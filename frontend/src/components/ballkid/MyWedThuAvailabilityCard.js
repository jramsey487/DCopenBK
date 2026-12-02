import React, { useEffect, useState } from "react";
import { Alert, Button, FormControl, InputLabel, MenuItem, Select } from "@mui/material";
import { ProfileCard } from "./BallkidProfileLayout";
import { api } from "../api";

const AVAILABILITY = [
  ["unavailable", "Unavailable"],
  ["wed", "Wednesday"],
  ["thu", "Thursday"],
  ["both", "Both days"],
];
const LAST_DAYS = [
  ["", "Not set"],
  ["Monday", "Monday"],
  ["Tuesday", "Tuesday"],
  ["Wednesday", "Wednesday"],
  ["Thursday", "Thursday"],
  ["Friday", "Friday"],
  ["Saturday", "Saturday"],
  ["Sunday", "Sunday"],
  ["End", "End of tournament"],
];

export default function MyWedThuAvailabilityCard() {
  const [data, setData] = useState(null);
  const [availability, setAvailability] = useState("unavailable");
  const [lastDay, setLastDay] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api("/api/my-wed-thu-availability")
      .then((result) => {
        if (cancelled) return;
        setData(result);
        setAvailability(result.availability || "unavailable");
        setLastDay(result.last_day || "");
      })
      .catch((e) => {
        if (!cancelled) {
          setMessage(e.message || "Could not load your availability.");
          setIsError(true);
        }
      });
    return () => { cancelled = true; };
  }, []);

  const save = async () => {
    setSaving(true);
    setMessage("");
    setIsError(false);
    try {
      const result = await api("/api/my-wed-thu-availability", {
        method: "PATCH",
        body: { ...(data?.availability_locked ? {} : { availability }), last_day: lastDay },
      });
      setData(result);
      setAvailability(result.availability || "unavailable");
      setLastDay(result.last_day || "");
      setMessage(result.availability_update_rejected ? "Last day saved. Wed/Thu availability is locked; contact a chairperson for changes." : "Availability saved.");
    } catch (e) {
      setMessage(e.message || "Could not save your availability.");
      setIsError(true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <ProfileCard title="Tournament availability">
      <div className="ballkid-profile-card-body--padded">
        <p>Update your Wednesday/Thursday availability and your last day of tournament service. Your assignment is managed separately by chairpersons.</p>
        {data?.availability_locked ? (
          <Alert severity="warning" sx={{ mb: 2 }}>
            Wed/Thu availability self-service closed{data.availability_deadline ? ` after ${data.availability_deadline}` : ""}. Contact a chairperson to request a change. You can still update your last day.
          </Alert>
        ) : data?.availability_deadline ? (
          <Alert severity="info" sx={{ mb: 2 }}>
            You can update Wed/Thu availability through Monday, {data.availability_deadline}, inclusive.
          </Alert>
        ) : null}
        <FormControl fullWidth size="small" sx={{ mb: 2 }}>
          <InputLabel id="my-wed-thu-availability-label">Wed/Thu availability</InputLabel>
          <Select
            labelId="my-wed-thu-availability-label"
            value={availability}
            label="Wed/Thu availability"
            disabled={Boolean(data?.availability_locked)}
            onChange={(event) => setAvailability(event.target.value)}
          >
            {AVAILABILITY.map(([value, label]) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
          </Select>
        </FormControl>
        <FormControl fullWidth size="small" sx={{ mb: 2 }}>
          <InputLabel id="my-last-day-label">Last day of service</InputLabel>
          <Select
            labelId="my-last-day-label"
            value={lastDay}
            label="Last day of service"
            onChange={(event) => setLastDay(event.target.value)}
          >
            {LAST_DAYS.map(([value, label]) => <MenuItem key={value || "blank"} value={value}>{label}</MenuItem>)}
          </Select>
        </FormControl>
        <Button variant="contained" onClick={save} disabled={saving}>
          {saving ? "Saving…" : "Save availability"}
        </Button>
        {message ? <Alert severity={isError ? "error" : "success"} sx={{ mt: 2 }}>{message}</Alert> : null}
      </div>
    </ProfileCard>
  );
}
