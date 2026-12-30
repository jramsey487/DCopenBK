import React, { useEffect, useMemo, useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import { Alert, Button, Chip, CircularProgress, Paper, Stack, Typography } from "@mui/material";
import GroupsOutlinedIcon from "@mui/icons-material/GroupsOutlined";
import HowToRegOutlinedIcon from "@mui/icons-material/HowToRegOutlined";
import CalendarMonthOutlinedIcon from "@mui/icons-material/CalendarMonthOutlined";
import AdminPanelSettingsOutlinedIcon from "@mui/icons-material/AdminPanelSettingsOutlined";
import { api } from "./api";
import { Banners, getIsSuperuser, getToday } from "./Utils";
import "./chairperson-home.css";

function MetricCard({ label, value, detail, icon: Icon, to }) {
  return <RouterLink className="chair-home-metric-link" to={to}><Paper className="chair-home-metric" elevation={0}>
    <div className="chair-home-metric__top"><span>{label}</span><Icon aria-hidden="true" /></div>
    <Typography variant="h3" className="chair-home-metric__value">{value}</Typography>
    <Typography variant="body2" className="chair-home-muted">{detail}</Typography>
  </Paper></RouterLink>;
}
function ActionCard({ title, description, to }) {
  return <Paper className="chair-home-action" elevation={0}><div><Typography variant="subtitle1" fontWeight={750}>{title}</Typography><Typography variant="body2" className="chair-home-muted">{description}</Typography></div><Button component={RouterLink} to={to} size="small" variant="outlined">Open</Button></Paper>;
}
export default function ChairpersonHomePage() {
  const isSuperuser = getIsSuperuser();
  const [roster, setRoster] = useState([]);
  const [shifts, setShifts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    let cancelled = false;
    Promise.all([api("/api/list"), api(`/api/get-schedule?date=${encodeURIComponent(getToday())}`)])
      .then(([list, schedule]) => { if (!cancelled) { setRoster(Array.isArray(list) ? list.filter(p => !p.is_cut) : []); setShifts(Array.isArray(schedule) ? schedule : []); setError(""); } })
      .catch(err => { if (!cancelled) setError(err.message || "Could not load the operations overview."); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);
  const checkedIn = useMemo(() => roster.filter(p => p.is_checked_in).length, [roster]);
  const teamsScheduled = useMemo(() => new Set(shifts.map(s => s.team).filter(t => t != null)).size, [shifts]);
  const dateLabel = new Date().toLocaleDateString([], { weekday: "long", month: "long", day: "numeric" });
  return <main className="page chair-home-page"><Banners />
    <header className="chair-home-welcome"><div><p className="chair-home-eyebrow">DC OPEN BALLCREW · OPERATIONS</p><Typography component="h1" variant="h4">Operations Overview</Typography><Typography className="chair-home-muted">{dateLabel}</Typography></div><Chip color="primary" variant="outlined" label={isSuperuser ? "Superuser access" : "Chairperson"} /></header>
    {error ? <Alert severity="warning" sx={{ mb: 2 }}>{error} Navigation and actions remain available below.</Alert> : null}
    <section className="chair-home-section"><div className="chair-home-section-heading"><Typography variant="h6">Today's snapshot</Typography><Button component={RouterLink} to="/checkin" size="small">Open check-in</Button></div>
      {loading ? <div className="chair-home-loading"><CircularProgress size={26} /> Loading tournament activity…</div> : <div className="chair-home-metrics">
        <MetricCard label="Active ballcrew" value={roster.length} detail="Not marked cut" icon={GroupsOutlinedIcon} to="/list" />
        <MetricCard label="Checked in" value={checkedIn} detail={roster.length ? `${roster.length - checkedIn} not checked in` : "No roster data"} icon={HowToRegOutlinedIcon} to="/checkin" />
        <MetricCard label="Today's shifts" value={shifts.length} detail={`${teamsScheduled} teams scheduled`} icon={CalendarMonthOutlinedIcon} to="/schedule" />
      </div>}
    </section>
    <section className="chair-home-section"><Typography variant="h6" sx={{ mb: 1.5 }}>Operations</Typography><div className="chair-home-actions">
      <ActionCard title="Check-In" description="See arrivals, check ballcrew in or out, and review shift details." to="/checkin" />
      <ActionCard title="Applications & tryouts" description="Review applicants, tryout evaluations, and sizing." to="/applications" />
      <ActionCard title="Teams" description="Review team assignments, rosters, and shift groups." to="/teams" />
      <ActionCard title="Schedule" description="View court assignments and the full team schedule." to="/schedule" />
      <ActionCard title="Morning Meeting" description="Open daily trivia and the meeting workspace." to="/trivia" />
      <ActionCard title="Ratings & feedback" description="Review ballcrew evaluations and shared feedback." to="/ratings" />
      <ActionCard title="Banners & Alerts" description="Manage ballcrew information and send alerts." to="/announcements" />
      <ActionCard title="Post-Tourney" description="Review closeout tasks, feedback delivery, and records." to="/post-tourney" />
    </div></section>
    {isSuperuser ? <section className="chair-home-section chair-home-admin"><div className="chair-home-section-heading"><Stack direction="row" spacing={1} alignItems="center"><AdminPanelSettingsOutlinedIcon color="primary" /><Typography variant="h6">System administration</Typography></Stack><Chip size="small" color="warning" variant="outlined" label="Superuser only" /></div><div className="chair-home-actions">
      <ActionCard title="Debug & diagnostics" description="Inspect application diagnostics and configuration." to="/debug" />
      <ActionCard title="Database Query" description="Access restricted database query tools." to="/database-query" />
      <ActionCard title="Action Log" description="Review recorded administrative actions." to="/action-log" />
      <ActionCard title="Season Rollover" description="Access season transition and archive tools." to="/season-rollover" />
    </div></section> : null}
    <div className="chair-home-footer"><Typography variant="body2" className="chair-home-muted">Live figures use the current roster and today's published schedule.</Typography><Button component={RouterLink} to="/list" size="small">Open full ballcrew list</Button></div>
  </main>;
}