import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  FormControl,
  MenuItem,
  Paper,
  Select,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import { api } from "../api";

const ASSIGNMENTS = [
  ["unassigned", "Unassigned"],
  ["wed", "Wednesday"],
  ["thu", "Thursday"],
  ["both", "Both"],
];
const AVAILABILITY = [\n  ["unavailable", "Unavailable"],\n  ["wed", "Wednesday"],\n  ["thu", "Thursday"],\n  ["both", "Both days"],\n];\nconst LAST_DAYS = [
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

export default function WedThuRosterPanel() {
  const [rows, setRows] = useState([]);
  const [counts, setCounts] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    api("/api/wed-thu-roster")
      .then((data) => {
        setRows(data.rows || []);
        setCounts(data.counts || null);
        setError("");
      })
      .catch((e) => setError(e.message || "Could not load the Wed/Thu roster."))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const update = async (row, patch) => {
    setError("");
    try {
      const updated = await api(`/api/wed-thu-roster/${row.ballkid_id}`, {
        method: "PATCH",
        body: patch,
      });
      setRows((current) => current.map((item) =>
        item.ballkid_id === row.ballkid_id ? { ...item, ...updated } : item
      ));
      load();
    } catch (e) {
      setError(e.message || "Could not save the roster change.");
    }
  };

  const capacityAlert = (day, count) => {
    if (count > 60) return { severity: "error", text: `${day}: ${count}/60 assigned (over capacity by ${count - 60}).` };
    if (count < 60) return { severity: "warning", text: `${day}: ${count}/60 assigned (${60 - count} short of target).` };
    return { severity: "success", text: `${day}: fully staffed at 60/60.` };
  };

  return (
    <Paper variant="outlined" sx={{ p: { xs: 1.5, md: 2 }, mb: 2, minWidth: 0 }}>
      <Typography variant="h6" sx={{ mb: 0.5 }}>Wednesday / Thursday roster</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
        Assignments are separate from cut decisions. Application preferences prefill the roster; chairpersons can change assignments here. A cut volunteer is never returned to this roster.
      </Typography>
      {error ? <Alert severity="error" sx={{ mb: 1.5 }}>{error}</Alert> : null}
      {counts ? (
        <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 1, mb: 1.5 }}>
          {[capacityAlert("Wednesday", counts.wednesday), capacityAlert("Thursday", counts.thursday)].map((item) => (
            <Alert key={item.text} severity={item.severity} sx={{ py: 0 }}>
              {item.text}
            </Alert>
          ))}
          <Typography variant="body2" color="text.secondary" sx={{ gridColumn: "1 / -1" }}>
            {counts.unique} unique assigned (target about 80) • {counts.both} both days • {counts.wednesday_only} Wednesday only • {counts.thursday_only} Thursday only • {counts.unassigned} unassigned
          </Typography>
        </Box>
      ) : null}
      {loading && !rows.length ? <Typography>Loading roster…</Typography> : null}
      <TableContainer sx={{ maxHeight: 520 }}>
        <Table size="small" stickyHeader>
          <TableHead>
            <TableRow>
              <TableCell>Ballcrew</TableCell>
              <TableCell>Availability</TableCell>
              <TableCell>Assignment</TableCell>
              <TableCell>Last day</TableCell>
              <TableCell>Review flags</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.ballkid_id} hover>
                <TableCell sx={{ whiteSpace: "nowrap" }}>{row.name}</TableCell>
                <TableCell sx={{ minWidth: 150 }}>
                  <FormControl size="small" fullWidth>
                    <Select
                      value={row.availability}
                      onChange={(event) => update(row, { availability: event.target.value })}
                      aria-label={`Availability for ${row.name}`}
                    >
                      {AVAILABILITY.map(([value, label]) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
                    </Select>
                  </FormControl>
                </TableCell>
                <TableCell sx={{ minWidth: 150 }}>
                  <FormControl size="small" fullWidth>
                    <Select
                      value={row.assignment}
                      onChange={(event) => update(row, { assignment: event.target.value })}
                      aria-label={`Wed Thu assignment for ${row.name}`}
                    >
                      {ASSIGNMENTS.map(([value, label]) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
                    </Select>
                  </FormControl>
                </TableCell>
                <TableCell sx={{ minWidth: 150 }}>
                  <FormControl size="small" fullWidth>
                    <Select
                      value={row.last_day || ""}
                      onChange={(event) => update(row, { last_day: event.target.value })}
                      aria-label={`Last day for ${row.name}`}
                    >
                      {LAST_DAYS.map(([value, label]) => <MenuItem key={value || "blank"} value={value}>{label}</MenuItem>)}
                    </Select>
                  </FormControl>
                </TableCell>
                <TableCell sx={{ minWidth: 220 }}>
                  {row.conflicts?.length ? (
                    <Box>
                      {row.conflicts.map((message, index) => (
                        <Typography key={index} variant="caption" color="error" display="block">{message}</Typography>
                      ))}
                    </Box>
                  ) : <Typography variant="caption" color="text.secondary">No conflicts</Typography>}
                </TableCell>
              </TableRow>
            ))}
            {!loading && !rows.length ? (
              <TableRow><TableCell colSpan={5}>No active ballcrew available for Wed/Thu planning.</TableCell></TableRow>
            ) : null}
          </TableBody>
        </Table>
      </TableContainer>
    </Paper>
  );
}
