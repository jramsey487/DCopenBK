import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import Button from "@mui/material/Button";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import IconButton from "@mui/material/IconButton";
import Badge from "@mui/material/Badge";
import NotificationsNoneOutlinedIcon from "@mui/icons-material/NotificationsNoneOutlined";

import BallcrewLogo from "./BallcrewLogo";
import MobileNavDrawer from "./MobileNavDrawer";
import { getLocalStorage, getIsSuperuser, useIsMobile } from "./Utils";
import { removeDeviceSubscriptionOnLogout } from "./pushLogout";
import { api, clearApiCache } from "./api";
import "./navbar.css";

const ballkidTabs = [
  { label: "By Name", url: "/list" },
  { label: "Teams", url: "/teams" },
  { label: "Schedule", url: "/schedule", subtabs: [{ label: "Team Schedule", url: "/schedule" }, { label: "Practice Schedule", url: "/practice-schedule" }] },
  { label: "Tickets", url: "/tickets" },
  { label: "Reference", url: "/reference" },
];

const captainTabs = [
  { label: "By Name", url: "/list" },
  { label: "Teams", url: "/teams" },
  { label: "Schedule", url: "/schedule", subtabs: [{ label: "Team Schedule", url: "/schedule" }, { label: "Practice Schedule", url: "/practice-schedule" }] },
  { label: "Daily", url: "/nightly-brief", subtabs: [{ label: "Nightly Notes", url: "/nightly-brief" }] },
  { label: "Tickets", url: "/tickets" },
  { label: "Reference", url: "/reference" },
  { label: "Tryout Review", url: "/tryout-review" },
  {
    label: "Ratings",
    url: "/rate-by-name",
    subtabs: [
      { label: "Rate By Current Team", url: "/rate-by-team" },
      { label: "Rate By Past Team", url: "/rate-by-past-team" },
      { label: "Rate By Name", url: "/rate-by-name" },
      { label: "View My Ratings", url: "/my-ratings" },
    ],
  },
];

const chairpersonTabs = [
  {
    label: "Applications",
    url: "/applications",
    subtabs: [
      { label: "Apply", url: "/apply" },
      { label: "Application Launch", url: "/application-launch" },
      { label: "Review Applications", url: "/applications" },
      { label: "Submit Tryout Review", url: "/tryout-review" },
      { label: "Sizing Report", url: "/sizing-report" },
    ],
  },
  {
    label: "List",
    url: "/checkin",
    subtabs: [
      { label: "Check-In", url: "/checkin" },
      { label: "By Name", url: "/list" },
      { label: "Cut", url: "/cut" },
      { label: "Inactive", url: "/inactive" },
    ],
  },
  {
    label: "Teams",
    url: "/teams",
    subtabs: [
      { label: "Teams", url: "/teams" },
      { label: "Finals Teams", url: "/finals-teams" },
      { label: "Past Finals Teams", url: "/past-finals" },
      { label: "Shift Groups", url: "/shift-groups" },
    ],
  },
  { label: "Schedule", url: "/schedule", subtabs: [{ label: "Team Schedule", url: "/schedule" }, { label: "Practice Schedule", url: "/practice-schedule" }] },
  {
    label: "Daily",
    url: "/nightly-brief",
    subtabs: [
      { label: "Nightly Notes", url: "/nightly-brief" },
      { label: "Morning Meeting", url: "/trivia" },
    ],
  },
  {
    label: "Ratings",
    url: "/ratings",
    subtabs: [
      { label: "Rate By Current Team", url: "/rate-by-team" },
      { label: "Rate By Past Team", url: "/rate-by-past-team" },
      { label: "Rate By Name", url: "/rate-by-name" },
      { label: "View Ratings", url: "/ratings" },
      { label: "View My Ratings", url: "/my-ratings" },
    ],
  },
  {
    label: "Leaderboards",
    url: "/leaderboards",
    subtabs: [
      { label: "Check-in", url: "/leaderboards/checkin" },
      { label: "Court Time", url: "/leaderboards/court" },
      { label: "Ratings - Ballkid", url: "/leaderboards/ballkid" },
      { label: "Ratings - Captain", url: "/leaderboards/captain" },
    ],
  },
  { label: "Tickets", url: "/tickets" },
  { label: "Reference", url: "/reference" },
  {
    label: "Admin",
    url: "/database-query",
    subtabs: [
      { label: "Banners & Alerts", url: "/announcements" },
      { label: "Tournament Settings", url: "/tournament-settings" },
      { label: "Database Query", url: "/database-query" },
      { label: "Debug", url: "/debug" },
    ],
  },
  { label: "Post-Tourney", url: "/post-tourney" },
];

const ballkidAccountTab = {
  label: "Account",
  url: "/me",
  subtabs: [
    { label: "My Profile", url: "/me" },
    { label: "Account Settings", url: "/settings" },
    { label: "Feedback", url: "/feedback" },
    { label: "Logout", url: "/login" },
  ],
};

const captainAccountTab = {
  label: "Account",
  url: "/me",
  subtabs: [
    { label: "My Profile", url: "/me" },
    { label: "Account Settings", url: "/settings" },
    { label: "Feedback", url: "/feedback" },
    { label: "Logout", url: "/login" },
  ],
};

const chairpersonAccountTab = {
  label: "Account",
  url: "/me",
  subtabs: [
    { label: "My Profile", url: "/me" },
    { label: "Account Settings", url: "/settings" },
    { label: "Feedback", url: "/feedback" },
    { label: "Logout", url: "/login" },
  ],
};

const ticketingTabs = [{ label: "Tickets", url: "/tickets" }];

const ticketingAccountTab = {
  label: "Account",
  url: "/tickets",
  subtabs: [{ label: "Logout", url: "/login" }],
};

function getUserInitials() {
  const username = getLocalStorage("username") || "";
  if (!username) {
    return "";
  }
  const parts = String(username).split(".").filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0] || ""}${parts[1][0] || ""}`.toUpperCase();
  }
  return String(username).slice(0, 2).toUpperCase();
}

function DesktopNavbarItem({ tab, useIconButton, setToken }) {
  const [anchorEl, setAnchorEl] = useState(null);
  const [overButton, setOverButton] = useState(false);
  const [overMenu, setOverMenu] = useState(false);

  const handleClose = () => {
    setOverButton(false);
    setOverMenu(false);
  };

  const handleLogout = () => {
    handleClose();
    // Must run before localStorage.clear(): it reads the auth token first.
    if (getLocalStorage("group") !== "ticketing") {
      removeDeviceSubscriptionOnLogout();
    }
    clearApiCache();
    setToken("");
    localStorage.clear();
  };

  const enterButton = (e) => {
    setOverButton(true);
    setAnchorEl(e.currentTarget);
  };

  const leaveButton = () => {
    setTimeout(() => {
      setOverButton(false);
    }, 50);
  };

  const enterMenu = () => {
    setOverMenu(true);
  };

  const leaveMenu = () => {
    setOverMenu(false);
  };

  return (
    <div>
      {useIconButton ? (
        <IconButton
          className="app-navbar-account-btn"
          disableRipple
          onMouseEnter={enterButton}
          onMouseLeave={leaveButton}
          component={Link}
          to={tab.url}
          aria-label={tab.label}
        >
          <span className="app-navbar-account-initials" aria-hidden="true">
            {getUserInitials()}
          </span>
        </IconButton>
      ) : (
        <Button
          className="app-navbar-tab-btn"
          onMouseEnter={enterButton}
          onMouseLeave={leaveButton}
          component={Link}
          to={tab.url}
        >
          {tab.label}
        </Button>
      )}

      {!tab.subtabs ? (
        ""
      ) : (
        <Menu
          className="app-navbar-dropdown"
          anchorEl={anchorEl}
          open={overButton || overMenu}
          anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
          transformOrigin={{ vertical: "top", horizontal: "right" }}
          sx={{
            pointerEvents: "none",
          }}
          disableRestoreFocus
          PaperProps={{
            elevation: 0,
            className: "app-navbar-dropdown-paper",
          }}
          MenuListProps={{
            className: "app-navbar-dropdown-list",
            onMouseEnter: enterMenu,
            onMouseLeave: leaveMenu,
            style: { pointerEvents: "auto" },
          }}
        >
          {tab.subtabs.map((subtab) => (
            <MenuItem
              key={subtab.label}
              className={
                subtab.label === "Logout"
                  ? "app-navbar-dropdown-item logout"
                  : "app-navbar-dropdown-item"
              }
              component={Link}
              to={subtab.url}
              onClick={subtab.label !== "Logout" ? handleClose : handleLogout}
            >
              {subtab.label}
            </MenuItem>
          ))}
        </Menu>
      )}
    </div>
  );
}

function NotificationCenterHeaderButton({ unreadCount = 0 }) {
  return (
    <IconButton
      className="app-navbar-messages-btn"
      component={Link}
      to="/notifications"
      aria-label={unreadCount ? `Notifications and messages, ${unreadCount} unread` : "Notifications and messages"}
      title={unreadCount ? `Notifications & Messages (${unreadCount} unread)` : "Notifications & Messages"}
      disableRipple
    >
      <Badge
        badgeContent={unreadCount}
        color="error"
        max={99}
        overlap="circular"
        invisible={!unreadCount}
      >
        <NotificationsNoneOutlinedIcon />
      </Badge>
    </IconButton>
  );
}

export default function Navbar({ isLoggedIn, setToken }) {
  const group = getLocalStorage("group");
  const isSuperuser = getIsSuperuser();
  const isMobile = useIsMobile();
  const [messagingStatus, setMessagingStatus] = useState(null);
  const [notificationStatus, setNotificationStatus] = useState({ unread_count: 0 });

  useEffect(() => {
    if (!isLoggedIn || group === "ticketing") {
      setMessagingStatus(null);
      return undefined;
    }
    let cancelled = false;
    const refresh = () => api("/api/messaging/status")
      .then((data) => !cancelled && setMessagingStatus(data))
      .catch(() => !cancelled && setMessagingStatus(null));
    refresh();
    const timer = window.setInterval(refresh, 30000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [isLoggedIn, group]);


  useEffect(() => {
    if (!isLoggedIn || group === "ticketing") {
      setNotificationStatus({ unread_count: 0 });
      return undefined;
    }
    let cancelled = false;
    const refresh = () => api("/api/notification-feed?summary=1")
      .then((data) => !cancelled && setNotificationStatus(data))
      .catch(() => !cancelled && setNotificationStatus({ unread_count: 0 }));
    refresh();
    const timer = window.setInterval(refresh, 30000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [isLoggedIn, group]);

  var accountTab = {};
  var tabs = [];
  if (isSuperuser) {
    tabs = chairpersonTabs;
    accountTab = chairpersonAccountTab;
  } else switch (group) {
    case "ballkid":
      tabs = ballkidTabs;
      accountTab = ballkidAccountTab;
      break;
    case "captain":
      tabs = captainTabs;
      accountTab = captainAccountTab;
      break;
    case "chairperson":
      tabs = chairpersonTabs;
      accountTab = chairpersonAccountTab;
      break;
    case "ticketing":
      tabs = ticketingTabs;
      accountTab = ticketingAccountTab;
      break;
    default:
      break;
  }

  // Ballkids and captains use the personalized dashboard at "/".
  // Chairpeople retain the existing list landing page; ticketing stays on tickets.
  const homeUrl = !isLoggedIn
    ? "/login"
    : group === "ticketing"
    ? "/tickets"
    : !isSuperuser && (group === "ballkid" || group === "captain")
    ? "/"
    : "/list";

  return (
    <header className="app-navbar">
      <div className="app-navbar-inner">
        <div className="app-navbar-left">
          <Link className="app-navbar-brand" to={homeUrl} aria-label="Go to homepage" title="Home">
            <BallcrewLogo variant="crest" height={isMobile ? 36 : 42} />
            <span className="app-navbar-title">Mubadala DC Open Ballcrew</span>
          </Link>

          {isLoggedIn && !isMobile ? (
            <nav className="app-navbar-desktop-tabs" aria-label="Main">
              {tabs.map((tab) => (
                <DesktopNavbarItem
                  key={tab.label}
                  tab={tab}
                  useIconButton={false}
                />
              ))}
            </nav>
          ) : null}
        </div>

        <div className="app-navbar-right">
          {isLoggedIn && group !== "ticketing" ? (
            <NotificationCenterHeaderButton unreadCount={Number(notificationStatus.unread_count || 0) + Number(messagingStatus?.unread_count || 0)} />
          ) : null}
          {isLoggedIn ? (
            isMobile ? (
              <MobileNavDrawer
                group={group}
                isSuperuser={isSuperuser}
                setToken={setToken}
                messagingStatus={messagingStatus}
              />
            ) : (
              <DesktopNavbarItem
                tab={accountTab}
                useIconButton={true}
                setToken={setToken}
              />
            )
          ) : null}
        </div>
      </div>
      <div className="app-navbar-accent" aria-hidden="true" />
    </header>
  );
}
