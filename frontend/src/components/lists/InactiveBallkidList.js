import React, { useState, useEffect } from "react";

import Typography from "@mui/material/Typography";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import PersonRemoveOutlinedIcon from "@mui/icons-material/PersonRemoveOutlined";
import PriorityHighIcon from "@mui/icons-material/PriorityHigh";
import ArchiveOutlinedIcon from "@mui/icons-material/ArchiveOutlined";

import {
  LayoutButtons,
  getLocalStorage,
  SearchAndFilter,
  filterBallkids,
  BallkidCard,
  HelpIcon,
  Banners,
} from "../Utils";
import { inactive } from "../HelpMessages";
import { api } from "../api";
import "./ballkid-list-by-name.css";
import "../teams/teams-page.css";

function renderUnarchiveButton(ballkid, setUpdated) {
  return (
    <Button
      className="teams-chairperson-team-btn teams-chairperson-team-btn--keep ballkid-list-action-btn"
      variant="outlined"
      size="small"
      onMouseDown={(e) => e.stopPropagation()}
      onClick={(e) => {
        e.stopPropagation();
        e.preventDefault();
        api("/api/update-ballkid", {
          method: "PATCH",
          body: { first_name: ballkid.first_name, last_name: ballkid.last_name, is_active: true },
          invalidates: ["/api/list", "/api/sorted-list"],
        })
          .then(() => setUpdated(true))
          .catch((err) => window.alert(err.message));
      }}
    >
      Un-archive
    </Button>
  );
}

function renderUncutButton(ballkid, setUpdated) {
  return (
    <Button
      className="teams-chairperson-team-btn teams-chairperson-team-btn--keep ballkid-list-action-btn"
      variant="outlined"
      size="small"
      onMouseDown={(e) => e.stopPropagation()}
      onClick={(e) => {
        e.stopPropagation();
        e.preventDefault();
        api("/api/update-ballkid", {
          method: "PATCH",
          body: { first_name: ballkid.first_name, last_name: ballkid.last_name, is_cut: false },
          invalidates: ["/api/list", "/api/sorted-list"],
        })
          .then(() => setUpdated(true))
          .catch((err) => window.alert(err.message));
      }}
    >
      Un-cut
    </Button>
  );
}

function renderUnbanButton(ballkid, setUpdated) {
  return (
    <Button
      className="teams-chairperson-team-btn teams-chairperson-team-btn--keep ballkid-list-action-btn"
      variant="outlined"
      size="small"
      onMouseDown={(e) => e.stopPropagation()}
      onClick={(e) => {
        e.stopPropagation();
        e.preventDefault();
        api("/api/update-ballkid", {
          method: "PATCH",
          body: {
            ballkid_id: ballkid.id,
            is_banned: false,
          },
          invalidates: ["/api/list", "/api/sorted-list", "/api/inactive-list"],
        })
          .then(() => setUpdated(true))
          .catch((err) => window.alert(err.message));
      }}
    >
      Unban
    </Button>
  );
}

function renderBallkids(ballkids, section, layout, setUpdated) {
  return ballkids.length === 0 ? (
    <div className="ballkid-list-empty ballkid-list-section-content" style={{ textAlign: "left", marginBottom: "2rem" }}>
      There are currently no {section} ballkids.
    </div>
  ) : (
    <div
      className={
        layout === "grid"
          ? "ballkid-list-grid ballkid-list-section-content"
          : "ballkid-list-stack ballkid-list-section-content"
      }
      style={{ marginBottom: "2rem" }}
    >
      {ballkids.map((ballkid) => (
        <div className="ballkid-list-card-wrap" key={ballkid.id}>
          <BallkidCard
            ballkid={ballkid}
            renderAdditional={
              <Box textAlign="center" sx={{ mt: layout === "grid" ? 1 : 0 }}>
                {section === "banned" ? (
                  <Box sx={{ display: "flex", alignItems: "center", gap: 1, justifyContent: "center", flexWrap: "wrap" }}>
                    <Typography color="error.main" variant="caption" fontWeight={700}>
                      BANNED
                    </Typography>
                    {renderUnbanButton(ballkid, setUpdated)}
                  </Box>
                ) : section === "cut" ? (
                  renderUncutButton(ballkid, setUpdated)
                ) : renderUnarchiveButton(ballkid, setUpdated)}
              </Box>
            }
          />
        </div>
      ))}
    </div>
  );
}

export default function InactiveBallkidList(props) {
  const [archived, setArchived] = useState([]);
  const [cut, setCut] = useState([]);
  const [banned, setBanned] = useState([]);

  const [searchKeyword, setSearchKeyword] = useState("");
  const [filterGroup, setFilterGroup] = useState();
  const [layout, setLayout] = useState(getLocalStorage("layout") ?? "list");
  const [updated, setUpdated] = useState(false);

  const group = getLocalStorage("group");
  const filters = ["captain", "chairperson", "back", "net"];

  useEffect(() => {
    api("/api/inactive-list")
      .then((data) => {
        setBanned(data.filter((ballkid) => ballkid.is_banned === true));
        setArchived(
          data.filter(
            (ballkid) => ballkid.is_active === false && ballkid.is_banned !== true
          )
        );
        setCut(
          data.filter(
            (ballkid) =>
              ballkid.is_active === true &&
              ballkid.is_cut === true &&
              ballkid.is_banned !== true
          )
        );
      })
      .then(() => setUpdated(false))
      .catch((error) => window.alert(error.message));
  }, [updated]);

  return (
    <div className="page ballkid-list-page teams-page-shell">
      <Banners />

      <Box
        className="ballkid-list-title-row"
        sx={{ mb: 2, display: "flex", alignItems: "center", gap: 1 }}
      >
        <Typography className="ballkid-list-title" variant="h4">
          Inactive
        </Typography>
        <HelpIcon page="Inactive" message={inactive} />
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

      <Box
        className="sxs ballkid-list-section-head"
        sx={{
          mt: 3,
          alignItems: "center",
          borderBottom: "1px solid",
          borderColor: "divider",
          pb: 1,
        }}
      >
        <PersonRemoveOutlinedIcon
          sx={{ fontSize: 20, mr: 1, "& path": { strokeWidth: 1.2 } }}
        />
        <Typography variant="h6" sx={{ fontWeight: 600, fontSize: "1.1rem" }}>
          Cut Ballkids
        </Typography>
        &ensp;
        <Typography variant="body1" sx={{ opacity: 0.6, fontWeight: 500 }}>
          ({filterBallkids(cut, searchKeyword, filterGroup).length})
        </Typography>
      </Box>

      {renderBallkids(
        filterBallkids(cut, searchKeyword, filterGroup),
        "cut",
        layout,
        setUpdated
      )}

      <Box
        className="sxs ballkid-list-section-head"
        sx={{
          mt: 3,
          alignItems: "center",
          borderBottom: "1px solid",
          borderColor: "divider",
          pb: 1,
        }}
      >
        <ArchiveOutlinedIcon
          sx={{ fontSize: 20, mr: 1, "& path": { strokeWidth: 1.2 } }}
        />
        <Typography variant="h6" sx={{ fontWeight: 600, fontSize: "1.1rem" }}>
          Archived Ballkids
        </Typography>
        &ensp;
        <Typography variant="body1" sx={{ opacity: 0.6, fontWeight: 500 }}>
          ({filterBallkids(archived, searchKeyword, filterGroup).length})
        </Typography>
      </Box>

      {renderBallkids(
        filterBallkids(archived, searchKeyword, filterGroup),
        "archived",
        layout,
        setUpdated
      )}

      <Box
        className="sxs ballkid-list-section-head"
        sx={{
          mt: 3,
          alignItems: "center",
          borderBottom: "1px solid",
          borderColor: "divider",
          pb: 1,
        }}
      >
        <PriorityHighIcon
          sx={{ fontSize: 20, mr: 1, "& path": { strokeWidth: 1.2 } }}
        />
        <Typography variant="h6" sx={{ fontWeight: 600, fontSize: "1.1rem" }}>
          Banned Ballcrew
        </Typography>
        &ensp;
        <Typography variant="body1" sx={{ opacity: 0.6, fontWeight: 500 }}>
          ({filterBallkids(banned, searchKeyword, filterGroup).length})
        </Typography>
      </Box>

      {renderBallkids(
        filterBallkids(banned, searchKeyword, filterGroup),
        "banned",
        layout,
        setUpdated
      )}

    </div>
  );
}