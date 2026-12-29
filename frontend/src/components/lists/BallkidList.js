import React, { useEffect, useMemo, useState } from "react";

import Typography from "@mui/material/Typography";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";

import {
  LayoutButtons,
  SearchAndFilter,
  filterBallkids,
  getLocalStorage,
  BallkidCard,
  HelpIcon,
  Banners,
} from "../Utils";
import { api, useApi } from "../api";
import { list, listNonchairperson } from "../HelpMessages";
import "./ballkid-list-by-name.css";

function activeBallkids(data) {
  return (Array.isArray(data) ? data : []).filter(
    (ballkid) => ballkid.is_cut === false
  );
}

function shortDayName(value) {
  const dayNames = {
    Monday: "Mon",
    Tuesday: "Tue",
    Wednesday: "Wed",
    Thursday: "Thu",
    Friday: "Fri",
    Saturday: "Sat",
    Sunday: "Sun",
  };
  return dayNames[value] || value;
}

function BallkidOperationalInfo({ ballkid, shifts }) {
  const teamNumber = Number(ballkid.current_team);
  const teamShifts = Number.isFinite(teamNumber)
    ? shifts.filter((shift) => Number(shift.team) === teamNumber)
    : [];
  const now = Date.now();
  const isCheckedIn = ballkid.is_checked_in === true;
  const displayedShift = isCheckedIn
    ? teamShifts.find((shift) => {
        const start = new Date(shift.start).getTime();
        const end = shift.end
          ? new Date(shift.end).getTime()
          : start + 60 * 60 * 1000;
        return start <= now && end > now;
      })
    : teamShifts.find((shift) => new Date(shift.start).getTime() > now);
  const shiftTime = displayedShift
    ? new Date(displayedShift.start).toLocaleTimeString([], {
        hour: "numeric",
        minute: "2-digit",
      })
    : null;

  return (
    <Box className="ballkid-by-name-info">
      <Box className="ballkid-by-name-info__details">
        <span className={`ballkid-by-name-info__status ${isCheckedIn ? "is-checked-in" : "is-checked-out"}`}>
          {isCheckedIn ? "Checked in" : "Checked out"}
        </span>
        <span>
          {isCheckedIn
            ? "ON SHIFT"
            : displayedShift
              ? `Next shift: ${shiftTime}`
              : "No more shifts"}
        </span>
        <span>Court: {displayedShift?.court || "—"}</span>
        <span>Team #: {displayedShift?.team ?? ballkid.current_team ?? "—"}</span>
        <span>Last day: {shortDayName(ballkid.last_day || "End")}</span>
        <span>Checkout: {ballkid.checkout_comments || "End"}</span>
        <span className="ballkid-by-name-info__position">
          {ballkid.preferred_position || "Position not specified"}
        </span>
      </Box>
    </Box>
  );
}

export default function BallkidList() {
  const { data, error, loading, refetch } = useApi("/api/list", { ttl: 60000 });
  const ballkids = useMemo(
    () => (data === undefined ? null : activeBallkids(data)),
    [data]
  );

  const [shifts, setShifts] = useState([]);
  useEffect(() => {
    let cancelled = false;
    api("/api/get-next-shifts")
      .then((shiftData) => {
        if (!cancelled) {
          setShifts(Array.isArray(shiftData) ? shiftData : []);
        }
      })
      .catch(() => {
        if (!cancelled) setShifts([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const [searchKeyword, setSearchKeyword] = useState("");
  const [filterGroup, setFilterGroup] = useState();
  const [layout, setLayout] = useState(getLocalStorage("layout") ?? "list");

  const group = getLocalStorage("group");
  const filters = ["captain", "chairperson", "back", "net"];

  const filtered =
    ballkids == null ? [] : filterBallkids(ballkids, searchKeyword, filterGroup);

  let body;
  if (loading) {
    body = <div className="ballkid-list-empty">Loading ballkids…</div>;
  } else if (error && ballkids == null) {
    body = (
      <div className="ballkid-list-empty">
        {error.message}{" "}
        <Button size="small" onClick={refetch}>
          Retry
        </Button>
      </div>
    );
  } else if (!ballkids || ballkids.length === 0) {
    body = <div className="ballkid-list-empty">There are no ballkids to show.</div>;
  } else {
    body = (
      <div
        className={
          layout === "grid" ? "ballkid-list-grid" : "ballkid-list-stack"
        }
      >
        {filtered.map((ballkid) => (
          <div className="ballkid-list-card-wrap" key={ballkid.id}>
            <BallkidCard
              ballkid={ballkid}
              renderAdditional={
                <BallkidOperationalInfo ballkid={ballkid} shifts={shifts} />
              }
            />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="page ballkid-list-page">
      <Banners />

      <Box
        className="ballkid-list-title-row"
        sx={{ mb: 2, display: "flex", alignItems: "center", gap: 1 }}
      >
        <Typography className="ballkid-list-title" variant="h4">
          List by Name
        </Typography>
        <Typography className="ballkid-list-count" variant="h6">
          ({filtered.length})
        </Typography>
        <HelpIcon
          page="List By Name"
          message={group === "chairperson" ? list : listNonchairperson}
        />
        <Box sx={{ ml: "auto" }}>
          <LayoutButtons layout={layout} setLayout={setLayout} />
        </Box>
      </Box>

      <div className="ballkid-list-toolbar">
        <div className="ballkid-list-toolbar-search">
          <SearchAndFilter
            setSearchKeyword={setSearchKeyword}
            filterGroup={filterGroup}
            setFilterGroup={setFilterGroup}
            filters={group === "ballkid" ? filters : ["rookie", ...filters]}
          />
        </div>
      </div>

      {body}
    </div>
  );
}
