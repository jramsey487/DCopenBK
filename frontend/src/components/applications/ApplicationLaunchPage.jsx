import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Alert,
  Box,
  Collapse,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";

import { getAuthHeader } from "../Utils";

const DECISION_LABELS = {
  undecided: "Undecided",
  invite_back: "Invite back",
  must_try_out: "Must try out",
  no_notification: "No email notification",
};
const DELIVERY_LABELS = {
  not_sent: "Not sent",
  no_notification: "No email planned",
  sending: "Sending",
  sent: "Sent",
  failed: "Failed",
};

export default function ApplicationLaunchPage() {
  const [year, setYear] = useState("");
  const [availableYears, setAvailableYears] = useState([]);
  const [previewFilter, setPreviewFilter] = useState("all");
  const [roster, setRoster] = useState([]);
  const [count, setCount] = useState(0);
  const [tournamentStart, setTournamentStart] = useState("");
  const [tournamentEnd, setTournamentEnd] = useState("");
  const [tournamentConfigured, setTournamentConfigured] = useState(false);
  const [loading, setLoading] = useState(false);
  const [savingIds, setSavingIds] = useState({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [previewOpen, setPreviewOpen] = useState(false);
  const [preview, setPreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [selectedId, setSelectedId] = useState(null);
  const [sendLoading, setSendLoading] = useState(false);
  const [testEmailLoading, setTestEmailLoading] = useState(false);
  const [applicationsOpen, setApplicationsOpen] = useState(null);
  const [openingApplications, setOpeningApplications] = useState(false);
  const [interestPending, setInterestPending] = useState(null);
  const [notifyingInterest, setNotifyingInterest] = useState(false);
  const [interestListOpen, setInterestListOpen] = useState(false);
  const [interestEntries, setInterestEntries] = useState([]);
  const [interestSearch, setInterestSearch] = useState("");
  const [interestLoading, setInterestLoading] = useState(false);

  const undecidedCount = roster.filter(
    (person) => (person.decision || "undecided") === "undecided"
  ).length;
  const filteredPreviewResults = useMemo(() => {
    const results = preview?.results || [];
    if (previewFilter === "undecided") return results.filter((person) => person.decision === "undecided");
    if (previewFilter === "missing_email") return results.filter((person) => !person.email && ["invite_back", "must_try_out"].includes(person.decision));
    if (previewFilter === "failed") return results.filter((person) => person.status === "failed");
    return results;
  }, [preview, previewFilter]);
  const selectedRecipient = useMemo(
    () => preview?.results?.find((person) => person.ballkid_id === selectedId) || preview?.results?.[0] || null,
    [preview, selectedId]
  );

  const loadRoster = useCallback(async () => {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const rosterUrl = year
        ? `/api/applications/veterancy-roster?year=${encodeURIComponent(year)}`
        : "/api/applications/veterancy-roster";
      const response = await fetch(rosterUrl, { headers: getAuthHeader() });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.year || "Unable to load the prior-season roster.");
      }
      setAvailableYears(Array.isArray(data.available_years) ? data.available_years : []);
      setYear((current) => current || String(data.year));
      setRoster(Array.isArray(data.results) ? data.results : []);
      setCount(Number(data.count) || 0);
    } catch (err) {
      setError(err.message || "Unable to load the prior-season roster.");
      setRoster([]);
      setCount(0);
    } finally {
      setLoading(false);
    }
  }, [year]);

  useEffect(() => {
    loadRoster();
  }, [loadRoster]);

  const loadTargetTournament = useCallback(async () => {
    if (!year) return;
    try {
      const response = await fetch(
        `/api/applications/launch-tournament?year=${encodeURIComponent(Number(year) + 1)}`,
        { headers: getAuthHeader() }
      );
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.year || "Unable to load target tournament dates.");
      setError("");
      setTournamentStart(data.start_date || "");
      setTournamentEnd(data.end_date || "");
      setTournamentConfigured(Boolean(data.configured));
    } catch (err) {
      setTournamentConfigured(false);
      setError(err.message || "Unable to load target tournament dates.");
    }
  }, [year]);

  useEffect(() => {
    loadTargetTournament();
  }, [loadTargetTournament]);

  const loadLaunchSettings = useCallback(async () => {
    try {
      const settingsResponse = await fetch("/api/application-settings", {
        headers: getAuthHeader(),
      });
      if (settingsResponse.ok) {
        const settingsData = await settingsResponse.json();
        setApplicationsOpen(Boolean(settingsData.is_open));
      }
      const interestResponse = await fetch("/api/application-interest/summary", {
        headers: getAuthHeader(),
      });
      if (interestResponse.ok) {
        const interestData = await interestResponse.json();
        setInterestPending(Number(interestData.pending) || 0);
      }
    } catch (err) {
      // Keep launch controls disabled if settings couldn't be confirmed.
    }
  }, []);

  useEffect(() => {
    loadLaunchSettings();
  }, [loadLaunchSettings]);
  const loadInterestEntries = async () => {
    setInterestLoading(true);
    setError("");
    try {
      const response = await fetch("/api/application-interest/entries", {
        headers: getAuthHeader(),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Unable to load the interest list.");
      }
      setInterestEntries(Array.isArray(data.results) ? data.results : []);
    } catch (err) {
      setError(err.message || "Unable to load the interest list.");
    } finally {
      setInterestLoading(false);
    }
  };

  const toggleInterestList = async () => {
    const nextOpen = !interestListOpen;
    setInterestListOpen(nextOpen);
    if (nextOpen) await loadInterestEntries();
  };

  const exportInterestList = () => {
    const rows = [
      ["First name", "Email", "Notification status", "Joined", "Last notified"],
      ...filteredInterestEntries.map((entry) => [
        entry.first_name || "",
        entry.email || "",
        entry.notification_status,
        entry.created_at ? new Date(entry.created_at).toLocaleString() : "",
        entry.last_notified_at ? new Date(entry.last_notified_at).toLocaleString() : "",
      ]),
    ];
    const csv = rows.map((row) =>
      row.map((value) => {
        const text = String(value ?? "");
        const safeText = ["=", "+", "-", "@"].includes(text[0]) ? "'" + text : text;
        return `"${safeText.replace(/"/g, '""')}"`;
      }).join(",")
    ).join("\r\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "dcopenbk-interest-list.csv";
    link.click();
    URL.revokeObjectURL(url);
  };

  const filteredInterestEntries = useMemo(() => {
    const query = interestSearch.trim().toLowerCase();
    if (!query) return interestEntries;
    return interestEntries.filter((entry) =>
      `${entry.first_name || ""} ${entry.email || ""}`.toLowerCase().includes(query)
    );
  }, [interestEntries, interestSearch]);


  const loadPreview = async () => {
    if (!year) return;
    setPreviewLoading(true);
    setError("");
    try {
      const response = await fetch(
        `/api/applications/launch-preview?source_year=${encodeURIComponent(year)}`,
        { headers: getAuthHeader() }
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || data.source_year || "Unable to build email preview.");
      }
      setPreview(data);
      setSelectedId((current) =>
        data.results?.some((person) => person.ballkid_id === current)
          ? current
          : data.results?.[0]?.ballkid_id ?? null
      );
      setPreviewOpen(true);
    } catch (err) {
      setError(err.message || "Unable to build email preview.");
    } finally {
      setPreviewLoading(false);
    }
  };

  const saveDecision = async (ballkidId, nextDecision) => {
    const previousDecision =
      roster.find((person) => person.ballkid_id === ballkidId)?.decision ||
      "undecided";
    setError("");
    setNotice("");
    setRoster((current) =>
      current.map((person) =>
        person.ballkid_id === ballkidId
          ? { ...person, decision: nextDecision }
          : person
      )
    );
    setSavingIds((current) => ({ ...current, [ballkidId]: true }));

    try {
      const response = await fetch(
        `/api/applications/veterancy-roster/${ballkidId}/decision`,
        {
          method: "PATCH",
          headers: getAuthHeader(),
          body: JSON.stringify({ year: Number(year) + 1, decision: nextDecision }),
        }
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.decision || data.detail || "Unable to save decision.");
      }
      setNotice(`Saved ${DECISION_LABELS[nextDecision]} for application season ${data.year}.`);
    } catch (err) {
      setRoster((current) =>
        current.map((person) =>
          person.ballkid_id === ballkidId
            ? { ...person, decision: previousDecision }
            : person
        )
      );
      setError(err.message || "Unable to save decision.");
    } finally {
      setSavingIds((current) => ({ ...current, [ballkidId]: false }));
    }
  };

  const openApplications = async () => {
    if (applicationsOpen || openingApplications) return;
    if (!window.confirm("Open applications to the public now?")) return;
    setOpeningApplications(true);
    setError("");
    try {
      const response = await fetch("/api/application-settings", {
        method: "PATCH",
        headers: getAuthHeader(),
        body: JSON.stringify({ is_open: true }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Unable to open applications.");
      }
      setApplicationsOpen(Boolean(data.is_open));
      setNotice("Applications are now open.");
      await loadLaunchSettings();
    } catch (err) {
      setError(err.message || "Unable to open applications.");
    } finally {
      setOpeningApplications(false);
    }
  };

  const notifyInterestList = async () => {
    if (!applicationsOpen || notifyingInterest) return;
    if (!window.confirm("Email everyone on the interest list who has not been notified yet?")) return;
    setNotifyingInterest(true);
    setError("");
    try {
      const response = await fetch("/api/application-interest/notify", {
        method: "POST",
        headers: getAuthHeader(),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Unable to notify the interest list.");
      }
      setInterestPending(Number(data.remaining_after) || 0);
      setNotice(`Interest-list notification started for ${data.queued} people. ${data.remaining_after} remain for a later batch.`);
      await loadLaunchSettings();
    } catch (err) {
      setError(err.message || "Unable to notify the interest list.");
    } finally {
      setNotifyingInterest(false);
    }
  };

  const sendLaunchEmails = async () => {
    if (!preview || !preview.year) return;
    setSendLoading(true);
    setError("");
    try {
      const response = await fetch("/api/applications/launch-send", {
        method: "POST",
        headers: getAuthHeader(),
        body: JSON.stringify({ source_year: Number(year) }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Unable to start invitation email batch.");
      }
      setNotice(`Started sending ${data.queued} returning-volunteer invitation emails for ${data.year}. Delivery progress will update automatically.`);
      await loadPreview();
    } catch (err) {
      setError(err.message || "Unable to start invitation email batch.");
    } finally {
      setSendLoading(false);
    }
  };


  const sendTestEmail = async () => {
    if (!selectedRecipient || !year || testEmailLoading) return;
    if (!window.confirm("Send this preview as a clearly marked test email to your chairperson account email only? The volunteer will not receive it.")) return;
    setTestEmailLoading(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch("/api/applications/launch-test-email", {
        method: "POST",
        headers: getAuthHeader(),
        body: JSON.stringify({
          ballkid_id: selectedRecipient.ballkid_id,
          source_year: Number(year),
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to send test email.");
      setNotice(`Test email sent to ${data.to}. It did not change the volunteer's delivery status.`);
    } catch (err) {
      setError(err.message || "Unable to send test email.");
    } finally {
      setTestEmailLoading(false);
    }
  };

  useEffect(() => {
    if (!previewOpen || !year) return undefined;
    let active = true;
    const refreshDelivery = async () => {
      try {
        const response = await fetch(
          `/api/applications/launch-preview?source_year=${encodeURIComponent(year)}`,
          { headers: getAuthHeader() }
        );
        if (!response.ok) return;
        const data = await response.json();
        if (active) setPreview(data);
      } catch {
        // The last confirmed preview remains visible if a background refresh fails.
      }
    };
    const interval = setInterval(refreshDelivery, 5000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, [previewOpen, year]);

  const canSend =
    preview &&
    preview.source_year === Number(year) &&
    preview.year === Number(year) + 1 &&
    preview.tournament_configured &&
    preview.applications_open &&
    preview.undecided.length === 0 &&
    preview.missing_email.length === 0 &&
    preview.sendable > 0 &&
    !preview.sending;

  return (
    <Paper sx={{ p: 3 }}>
      <Typography variant="h5" component="h1" gutterBottom>
        Application Launch
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        Start with the people who actually checked in during the selected
        tournament. The historical experience baseline is preserved through
        2026; verified check-in seasons from 2027 onward add to that total.
      </Typography>

      <Alert severity="info" sx={{ mb: 2 }}>
        This page records next-season invite-back / tryout decisions and previews
        returning-volunteer emails. Sending requires applications to be open.
        Email delivery is tracked per recipient so failed sends can be retried.
      </Alert>

      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 2,
          flexWrap: "wrap",
          mb: 2,
        }}
      >
        <FormControl size="small" sx={{ minWidth: 210 }}>
          <InputLabel id="launch-source-year-label">Prior tournament (check-ins)</InputLabel>
          <Select
            labelId="launch-source-year-label"
            label="Prior tournament (check-ins)"
            value={year}
            onChange={(event) => setYear(event.target.value)}
          >
            {availableYears.map((availableYear) => (
              <MenuItem key={availableYear} value={String(availableYear)}>
                {availableYear} check-ins → {Number(availableYear) + 1} applications
              </MenuItem>
            ))}
            {!availableYears.length && year ? <MenuItem value={year}>{year}</MenuItem> : null}
          </Select>
        </FormControl>
        <TextField
          label={`Tournament start (${Number(year) + 1})`}
          type="date"
          size="small"
          value={tournamentStart}
          InputLabelProps={{ shrink: true }}
          InputProps={{ readOnly: true }}
        />
        <TextField
          label={`Tournament end (${Number(year) + 1})`}
          type="date"
          size="small"
          value={tournamentEnd}
          InputLabelProps={{ shrink: true }}
          InputProps={{ readOnly: true }}
        />
        <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 300 }}>
          Set these dates in Admin Tools → Tournament Settings. Application Launch reads the saved tournament dates.
        </Typography>
        <Button variant="contained" onClick={loadRoster} disabled={loading || !year}>
          {loading ? "Loading…" : "Refresh roster"}
        </Button>
        <Button
          variant="outlined"
          onClick={loadPreview}
          disabled={previewLoading || !year}
        >
          {previewLoading ? "Building preview…" : "Preview launch emails"}
        </Button>
        <Button
          variant="outlined"
          onClick={openApplications}
          disabled={applicationsOpen !== false || openingApplications}
        >
          {openingApplications ? "Opening…" : applicationsOpen ? "Applications open" : "Open applications"}
        </Button>
        <Button
          variant="outlined"
          onClick={notifyInterestList}
          disabled={!applicationsOpen || notifyingInterest || interestPending === 0 || interestPending === null}
        >
          {notifyingInterest
            ? "Notifying…"
            : interestPending === null
              ? "Notify interest list"
              : `Notify interest list (${interestPending})`}
        </Button>
        <Typography color="text.secondary" variant="body2">
          {count} checked-in {count === 1 ? "person" : "people"} in {year || "—"}
        </Typography>
      </Box>

      <Box sx={{ mb: 2 }}>
        <Button
          variant="text"
          onClick={toggleInterestList}
          aria-expanded={interestListOpen}
          sx={{ px: 0, fontWeight: 600 }}
        >
          {interestListOpen ? "Hide interest list" : "View interest list"}
          {" "}({interestEntries.length || interestPending || 0})
        </Button>
        <Collapse in={interestListOpen} unmountOnExit>
          <Box sx={{ mt: 1, p: 2, border: 1, borderColor: "divider", borderRadius: 1 }}>
            <Box sx={{ display: "flex", gap: 1, alignItems: "center", flexWrap: "wrap", mb: 2 }}>
              <Typography variant="subtitle1" fontWeight={600}>
                Application interest list ({interestEntries.length})
              </Typography>
              <Box sx={{ flex: 1 }} />
              <Button size="small" onClick={loadInterestEntries} disabled={interestLoading}>
                Refresh
              </Button>
              <Button size="small" variant="outlined" onClick={exportInterestList} disabled={!filteredInterestEntries.length}>
                Export CSV
              </Button>
            </Box>
            <TextField
              size="small"
              fullWidth
              label="Search name or email"
              value={interestSearch}
              onChange={(event) => setInterestSearch(event.target.value)}
              sx={{ mb: 1.5 }}
            />
            {interestLoading ? (
              <Typography color="text.secondary" variant="body2">Loading interest list…</Typography>
            ) : (
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Name</TableCell>
                    <TableCell>Email</TableCell>
                    <TableCell>Notification</TableCell>
                    <TableCell>Joined</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {filteredInterestEntries.map((entry) => (
                    <TableRow key={entry.id}>
                      <TableCell>{entry.first_name || "—"}</TableCell>
                      <TableCell>{entry.email}</TableCell>
                      <TableCell>
                        {entry.notification_status === "notified"
                          ? "Notified"
                          : entry.notification_status === "already_applied"
                            ? "Already applied"
                            : "Not notified"}
                      </TableCell>
                      <TableCell>
                        {entry.created_at ? new Date(entry.created_at).toLocaleDateString() : "—"}
                      </TableCell>
                    </TableRow>
                  ))}
                  {!filteredInterestEntries.length ? (
                    <TableRow>
                      <TableCell colSpan={4}>
                        <Typography color="text.secondary" variant="body2">
                          {interestEntries.length ? "No entries match your search." : "No one is on the interest list yet."}
                        </Typography>
                      </TableCell>
                    </TableRow>
                  ) : null}
                </TableBody>
              </Table>
            )}
          </Box>
        </Collapse>
      </Box>

      {error ? <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert> : null}
      {notice ? <Alert severity="success" sx={{ mb: 2 }}>{notice}</Alert> : null}

      {roster.length > 0 ? (
        <Alert severity={undecidedCount > 0 ? "warning" : "success"} sx={{ mb: 2 }}>
          {undecidedCount > 0
            ? `${undecidedCount} of ${roster.length} returning volunteers still need a decision.`
            : `All ${roster.length} returning volunteers have a decision for ${Number(year) + 1}.`}
        </Alert>
      ) : null}

      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>Ballcrew</TableCell>
            <TableCell align="right">Veterancy</TableCell>
            <TableCell align="right">Historical baseline</TableCell>
            <TableCell align="right">Verified check-in seasons</TableCell>
            <TableCell>Last check-in</TableCell>
            <TableCell>Decision for {Number(year) + 1}</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {roster.map((person) => (
            <TableRow key={person.ballkid_id}>
              <TableCell>
                <Typography fontWeight={600}>{person.full_name}</Typography>
                {person.email ? (
                  <Typography variant="body2" color="text.secondary">
                    {person.email}
                  </Typography>
                ) : null}
              </TableCell>
              <TableCell align="right">{person.veterancy_years}</TableCell>
              <TableCell align="right">{person.historical_veterancy_years}</TableCell>
              <TableCell align="right">{person.verified_veterancy_years}</TableCell>
              <TableCell>
                {person.last_checkin
                  ? new Date(person.last_checkin).toLocaleDateString()
                  : "—"}
              </TableCell>
              <TableCell sx={{ minWidth: 190 }}>
                <FormControl size="small" fullWidth>
                  <InputLabel id={`launch-decision-label-${person.ballkid_id}`}>
                    Decision
                  </InputLabel>
                  <Select
                    labelId={`launch-decision-label-${person.ballkid_id}`}
                    label="Decision"
                    value={person.decision || "undecided"}
                    disabled={Boolean(savingIds[person.ballkid_id])}
                    onChange={(event) =>
                      saveDecision(person.ballkid_id, event.target.value)
                    }
                  >
                    <MenuItem value="undecided">Undecided</MenuItem>
                    <MenuItem value="invite_back">Invite back</MenuItem>
                    <MenuItem value="must_try_out">Must try out</MenuItem>
                    <MenuItem value="no_notification">No email notification</MenuItem>
                  </Select>
                </FormControl>
              </TableCell>
            </TableRow>
          ))}
          {!loading && roster.length === 0 ? (
            <TableRow>
              <TableCell colSpan={6}>
                <Typography color="text.secondary" sx={{ py: 2 }}>
                  No recorded check-ins found for this year.
                </Typography>
              </TableCell>
            </TableRow>
          ) : null}
        </TableBody>
      </Table>

      <Dialog open={previewOpen} onClose={() => setPreviewOpen(false)} fullWidth maxWidth="lg">
        <DialogTitle>
          Returning-volunteer email preview — {preview?.year}
        </DialogTitle>
        <DialogContent dividers>
          {preview ? (
            <>
              <Alert
                severity={!preview.tournament_configured || preview.undecided.length || preview.missing_email.length ? "warning" : preview.applications_open ? "success" : "info"}
                sx={{ mb: 2 }}
              >
                {preview.sendable} ready to send · {preview.sent || 0} sent · {preview.failed || 0} failed · {preview.remaining ?? preview.sendable} remaining. {preview.undecided.length} undecided; {preview.missing_email.length} missing email.
                {!preview.tournament_configured ? ` Tournament dates for ${preview.year} are not configured; sending is disabled.` : ` Tournament dates: ${preview.tournament_dates}.`}
                {!preview.applications_open ? " Applications are currently closed, so sending is disabled." : ""}
              </Alert>
              {preview.undecided.length ? (
                <Typography variant="body2" sx={{ mb: 1 }}>
                  Decisions needed: {preview.undecided.join(", ")}
                </Typography>
              ) : null}
              {preview.missing_email.length ? (
                <Typography variant="body2" sx={{ mb: 1 }}>
                  Missing email: {preview.missing_email.join(", ")}
                </Typography>
              ) : null}
              <FormControl size="small" sx={{ mb: 2, minWidth: 220 }}>
                <InputLabel id="launch-preview-filter-label">Filter recipients</InputLabel>
                <Select
                  labelId="launch-preview-filter-label"
                  label="Filter recipients"
                  value={previewFilter}
                  onChange={(event) => setPreviewFilter(event.target.value)}
                >
                  <MenuItem value="all">All recipients ({preview.results.length})</MenuItem>
                  <MenuItem value="undecided">Undecided ({preview.undecided.length})</MenuItem>
                  <MenuItem value="missing_email">Missing email ({preview.missing_email.length})</MenuItem>
                  <MenuItem value="failed">Failed delivery ({preview.failed || 0})</MenuItem>
                </Select>
              </FormControl>
              <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "minmax(260px, 0.8fr) minmax(0, 1.2fr)" }, gap: 2 }}>
                <Box sx={{ maxHeight: 360, overflow: "auto", border: 1, borderColor: "divider", borderRadius: 1 }}>
                  <Table size="small" stickyHeader>
                    <TableHead>
                      <TableRow>
                        <TableCell>Recipient</TableCell>
                        <TableCell>Status</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {filteredPreviewResults.length === 0 ? (
                        <TableRow>
                          <TableCell colSpan={2}>
                            <Typography color="text.secondary" variant="body2">No recipients match this filter.</Typography>
                          </TableCell>
                        </TableRow>
                      ) : null}
                      {filteredPreviewResults.map((person) => (
                        <TableRow
                          key={person.ballkid_id}
                          hover
                          selected={person.ballkid_id === selectedRecipient?.ballkid_id}
                          onClick={() => setSelectedId(person.ballkid_id)}
                          sx={{ cursor: "pointer" }}
                        >
                          <TableCell>
                            <Typography variant="body2" fontWeight={600}>{person.name}</Typography>
                            <Typography variant="caption" color="text.secondary">
                              {person.email || "No email"} · {DECISION_LABELS[person.decision]}
                            </Typography>
                          </TableCell>
                          <TableCell>
                            <Typography variant="caption">
                              {DELIVERY_LABELS[person.status] || person.status}
                            </Typography>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </Box>
                <Box>
                  {selectedRecipient ? (
                    <>
                      <Typography variant="subtitle2">{selectedRecipient.name} — {selectedRecipient.email || "No email address"}</Typography>
                      <TextField
                        label="Subject"
                        value={selectedRecipient.subject}
                        fullWidth
                        size="small"
                        margin="dense"
                        InputProps={{ readOnly: true }}
                      />
                      <Button
                        variant="outlined"
                        size="small"
                        sx={{ mt: 1, mb: 1 }}
                        onClick={sendTestEmail}
                        disabled={testEmailLoading || !selectedRecipient || !["invite_back", "must_try_out"].includes(selectedRecipient.decision)}
                      >
                        {testEmailLoading ? "Sending test…" : "Send test to my email"}
                      </Button>
                      <Typography variant="caption" display="block" color="text.secondary" sx={{ mb: 1 }}>
                        Sends only to your chairperson account email. The selected volunteer's sent status is unchanged.
                      </Typography>
                      <TextField
                        label="Email body"
                        value={selectedRecipient.text}
                        fullWidth
                        multiline
                        minRows={12}
                        margin="dense"
                        InputProps={{ readOnly: true }}
                      />
                      {selectedRecipient.last_error ? (
                        <Alert severity="error" sx={{ mt: 1 }}>{selectedRecipient.last_error}</Alert>
                      ) : null}
                    </>
                  ) : (
                    <Typography color="text.secondary">No recipients in this roster.</Typography>
                  )}
                </Box>
              </Box>
            </>
          ) : null}
        </DialogContent>
        <DialogActions>
          <Button onClick={loadPreview} disabled={previewLoading}>
            Refresh delivery status
          </Button>
          <Button onClick={() => setPreviewOpen(false)}>Close</Button>
          <Button
            variant="contained"
            onClick={sendLaunchEmails}
            disabled={!canSend || sendLoading}
          >
            {sendLoading ? "Starting…" : "Send invitation emails"}
          </Button>
        </DialogActions>
      </Dialog>
    </Paper>
  );
}
