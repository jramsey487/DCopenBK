import React, { useEffect, useMemo, useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import Avatar from "@mui/material/Avatar";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import CircularProgress from "@mui/material/CircularProgress";
import { api } from "./api";
import { Banners, getLocalStorage, getToday, ballkidImageSrc } from "./Utils";
import "./ballkid-home.css";
import DashboardTeamChat from "./messaging/DashboardTeamChat";

function formatTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

function sameTeam(person, team) {
  return Number(person.current_team) === Number(team);
}

function Teammate({ person }) {
  const [imageFailed, setImageFailed] = useState(false);
  const image = ballkidImageSrc(person.image);
  const name = [person.first_name, person.last_name].filter(Boolean).join(" ");

  return (
    <RouterLink
      className="ballkid-home-teammate"
      to={Number(person.id) === Number(getLocalStorage("ballkid_id")) ? "/me" : `/ballkid/${person.id}`}
      aria-label={`View ${name}'s profile`}
    >
      <Avatar
        className="ballkid-home-teammate__avatar"
        src={image && !imageFailed ? image : undefined}
        imgProps={{ loading: "lazy" }}
        onError={() => setImageFailed(true)}
      >
        {`${person.first_name?.[0] || ""}${person.last_name?.[0] || ""}`.toUpperCase()}
      </Avatar>
      <span className="ballkid-home-teammate__name">{person.first_name}</span>
      {person.is_captain ? <span className="ballkid-home-teammate__role">Captain</span> : null}
    </RouterLink>
  );
}

function DashboardCard({ title, action, children, className = "" }) {
  return (
    <section className={`ballkid-home-card ${className}`}>
      <div className="ballkid-home-card__heading">
        <h2>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export default function BallkidHomePage() {
  const ballkidId = getLocalStorage("ballkid_id");
  const isCaptain = getLocalStorage("group") === "captain";
  const [ballkid, setBallkid] = useState(null);
  const [teamRoster, setTeamRoster] = useState([]);
  const [captainTrivia, setCaptainTrivia] = useState([]);
  const [shifts, setShifts] = useState([]);
  const [showTeams, setShowTeams] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    Promise.all([
      api(`/api/get-ballkid/${ballkidId}`),
      api("/api/sorted-list"),
      api(`/api/get-schedule?date=${encodeURIComponent(getToday())}`),
      api("/api/get-tournament"),
      isCaptain ? api("/api/captain-team-trivia") : Promise.resolve({ facts: [] }),
    ])
      .then(([profile, list, schedule, tournament, trivia]) => {
        if (cancelled) return;
        setBallkid(profile);
        setTeamRoster(Array.isArray(list) ? list : []);
        setShifts(Array.isArray(schedule) ? schedule : []);
        setShowTeams(Boolean(tournament?.show_teams));
        setCaptainTrivia(Array.isArray(trivia?.facts) ? trivia.facts : []);
        setError("");
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Could not load your homepage.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [ballkidId]);

  const teamNumber = Number(ballkid?.current_team);
  const hasTeam = Number.isFinite(teamNumber) && teamNumber > 0;
  const myShifts = useMemo(
    () => hasTeam
      ? shifts.filter((shift) => Number(shift.team) === teamNumber)
      : [],
    [shifts, teamNumber, hasTeam]
  );
  const teammates = useMemo(
    () => hasTeam
      ? teamRoster.filter((person) => sameTeam(person, teamNumber) && !person.is_cut)
          .sort((a, b) => Number(b.is_captain) - Number(a.is_captain) || String(a.first_name).localeCompare(String(b.first_name)))
      : [],
    [teamRoster, teamNumber, hasTeam]
  );
  const now = Date.now();
  const nextShift = myShifts.find((shift) => {
    const start = new Date(shift.start).getTime();
    const end = shift.end ? new Date(shift.end).getTime() : start + 60 * 60 * 1000;
    return start <= now && end > now;
  }) || myShifts.find((shift) => new Date(shift.start).getTime() > now);

  if (loading) {
    return <div className="ballkid-home-loading"><CircularProgress size={28} /><span>Loading your homepage…</span></div>;
  }
  if (error || !ballkid) {
    return <main className="page ballkid-home-page"><Banners /><div className="ballkid-home-error">{error || "Your ballkid profile could not be found."}</div></main>;
  }

  const displayName = ballkid.first_name || "there";
  const checkedIn = Boolean(ballkid.is_checked_in);

  return (
    <main className="page ballkid-home-page">
      <Banners />
      <header className="ballkid-home-welcome">
        <div>
          <p className="ballkid-home-eyebrow">{isCaptain ? "YOUR CAPTAIN HOME" : "YOUR BALLCREW HOME"}</p>
          <h1>Welcome, {displayName}!</h1>
          <p>{new Date().toLocaleDateString([], { weekday: "long", month: "long", day: "numeric" })}</p>
        </div>
        <Button component={RouterLink} to="/me" variant="outlined" size="small">My Profile</Button>
      </header>

      <div className="ballkid-home-grid">
        <DashboardCard title="Check-in status" className="ballkid-home-status-card">
          <div className="ballkid-home-status">
            <Chip
              label={checkedIn ? "Checked in" : "Not checked in"}
              color={checkedIn ? "success" : "warning"}
              variant="filled"
            />
            <p>{checkedIn ? "You're checked in and ready for your shifts." : "Remember to check in when you arrive."}</p>
            <Button component={RouterLink} to="/list" variant="outlined" size="small">Open Ballkid List</Button>
          </div>
        </DashboardCard>

        <DashboardCard title="Next shift" action={<Button component={RouterLink} to="/schedule" size="small">Full schedule</Button>} className="ballkid-home-next-card">
          {nextShift ? (
            <div className="ballkid-home-next">
              <strong>{formatTime(nextShift.start)}</strong>
              <div><b>{nextShift.court || "Court to be announced"}</b><span>Team {nextShift.team}</span></div>
            </div>
          ) : (
            <p className="ballkid-home-muted">{hasTeam ? "No more shifts scheduled for today." : "Your team and shift assignments haven't been posted yet."}</p>
          )}
        </DashboardCard>

        <DashboardCard title="Today's court schedule" action={<Button component={RouterLink} to="/schedule" size="small">View schedule</Button>} className="ballkid-home-schedule-card">
          {myShifts.length ? (
            <div className="ballkid-home-shift-list">
              {myShifts.map((shift) => {
                const start = new Date(shift.start).getTime();
                const end = shift.end ? new Date(shift.end).getTime() : start + 60 * 60 * 1000;
                const active = start <= now && end > now;
                return (
                  <div className={`ballkid-home-shift ${active ? "is-active" : ""}`} key={shift.id || `${shift.start}-${shift.court}`}>
                    <time>{formatTime(shift.start)}</time>
                    <span>{shift.court || "Court TBD"}</span>
                    {active ? <Chip size="small" color="success" label="Now" /> : null}
                  </div>
                );
              })}
            </div>
          ) : <p className="ballkid-home-muted">No team schedule is available for today.</p>}
        </DashboardCard>

        <DashboardCard title={hasTeam ? `${isCaptain ? "Your Captain Team" : "My Team"} · Team ${teamNumber}` : "My Team"} action={<Button component={RouterLink} to="/teams" size="small">{isCaptain ? "Manage team" : "Team page"}</Button>} className="ballkid-home-team-card">
          {hasTeam ? (
            showTeams ? (
              teammates.length ? (
                <>
                  <div className="ballkid-home-team-grid">
                    {teammates.map((person) => <Teammate key={person.id} person={person} />)}
                  </div>
                  <p className="ballkid-home-muted">{teammates.length} team member{teammates.length === 1 ? "" : "s"} · Tap a headshot to view a profile</p>
                  {isCaptain ? <p className="ballkid-home-muted">You can coordinate your assigned team from the Teams page and team chat.</p> : null}
                </>
              ) : <p className="ballkid-home-muted">Your team roster will appear here once team assignments are published.</p>
            ) : <p className="ballkid-home-muted">Team assignments haven't been made visible yet.</p>
          ) : <p className="ballkid-home-muted">You haven't been assigned to a team yet.</p>}
          <Button component={RouterLink} to="/messages" size="small" variant="outlined" sx={{ mt: 1 }}>Team chat & messages</Button>
        </DashboardCard>

        <DashboardCard title="Team chat" className="ballkid-home-chat-card">
          <DashboardTeamChat />
        </DashboardCard>

        {isCaptain && hasTeam && showTeams ? (
          <DashboardCard title="Team trivia · Icebreakers" className="ballkid-home-trivia-card">
            <p className="ballkid-home-muted ballkid-home-trivia-intro">
              Interesting facts teammates shared in their applications. Use one as a conversation starter when the moment feels right.
            </p>
            {captainTrivia.length ? (
              <div className="ballkid-home-trivia-list">
                {captainTrivia.map((fact) => (
                  <article className="ballkid-home-trivia-item" key={fact.id}>
                    <p>{fact.fun_fact}</p>
                    <span>— {fact.name}</span>
                  </article>
                ))}
              </div>
            ) : (
              <p className="ballkid-home-muted">No reviewed team facts are available yet.</p>
            )}
          </DashboardCard>
        ) : null}

        <DashboardCard title="Tournament links" className="ballkid-home-links-card">
          <div className="ballkid-home-links">
            <Button component={RouterLink} to="/notifications" variant="text">Alerts & announcements</Button>
            <Button component={RouterLink} to="/practice-schedule" variant="text">Player Practice</Button>
            <Button component={RouterLink} to="/handbook" variant="text">Ballcrew handbook</Button>
            <Button component={RouterLink} to="/reference" variant="text">Reference</Button>
            <Button component={RouterLink} to="/tickets" variant="text">Tickets</Button>
          </div>
        </DashboardCard>
      </div>
    </main>
  );
}
