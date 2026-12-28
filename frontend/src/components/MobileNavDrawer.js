import React, { useEffect, useState, useMemo, useRef } from "react";
import { Link, useLocation } from "react-router-dom";

import IconButton from "@mui/material/IconButton";
import MenuIcon from "@mui/icons-material/Menu";
import EmojiEventsOutlinedIcon from "@mui/icons-material/EmojiEventsOutlined";
import BugReportOutlinedIcon from "@mui/icons-material/BugReportOutlined";
import FeedbackOutlinedIcon from "@mui/icons-material/FeedbackOutlined";
import ChatBubbleOutlineIcon from "@mui/icons-material/ChatBubbleOutline";

import { getLocalStorage } from "./Utils";
import { removeDeviceSubscriptionOnLogout } from "./pushLogout";
import { api, clearApiCache } from "./api";
import {
  NavIconRoster,
  NavIconTeams,
  NavIconSchedule,
  NavIconRatings,
  NavIconProfile,
  NavIconSettings,
  NavIconLogout,
  NavIconTickets,
  NavIconApplications,
  NavIconReference,
} from "./MobileNavIcons";
import "./mobile-nav-drawer.css";

function getInitials(firstName, lastName, username) {
  if (firstName && lastName) {
    return `${firstName[0]}${lastName[0]}`.toUpperCase();
  }
  const parts = String(username || "")
    .split(".")
    .filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return String(username || "?").slice(0, 2).toUpperCase();
}

function formatMeta(ballkid, group) {
  const parts = [];
  if (ballkid?.is_chairperson) {
    parts.push("Chairperson");
  } else if (ballkid?.is_captain) {
    parts.push("Captain");
  } else if (group === "captain") {
    parts.push("Captain");
  } else if (group === "chairperson") {
    parts.push("Chairperson");
  } else if (group === "ticketing") {
    parts.push("Ticketing");
  } else {
    parts.push("Ballkid");
  }

  const pos = ballkid?.preferred_position || ballkid?.position || "";
  if (pos) {
    const normalized = String(pos)
      .replace("Net/Back", "Net · Back")
      .replace("Back/Net", "Back · Net")
      .replace("/", " · ");
    if (!parts.includes(normalized)) {
      parts.push(normalized);
    }
  }
  return parts.join(" · ");
}

function pathActive(pathname, item) {
  if (item.match) {
    return item.match.some(
      (p) => pathname === p || pathname.startsWith(p + "/")
    );
  }
  return pathname === item.url || pathname.startsWith(item.url + "/");
}

function getNavSections(group, isSuperuser = false) {
  const list = {
    label: "List",
    Icon: NavIconRoster,
    items: [
      { label: "Check-In", url: "/checkin" },
      { label: "By Name", url: "/list" },
      { label: "Cut", url: "/cut" },
      { label: "Inactive", url: "/inactive" },
    ],
  };
  const applicationsChairperson = {
    label: "Applications",
    Icon: NavIconApplications,
    items: [
      { label: "Apply", url: "/apply" },
      { label: "Application Launch", url: "/application-launch" },
      { label: "Review Applications", url: "/applications" },
      { label: "Submit Tryout Review", url: "/tryout-review" },
      { label: "Sizing Report", url: "/sizing-report" },
    ],
  };
  const tryoutReviewCaptain = {
    label: "Tryout Review",
    url: "/tryout-review",
    Icon: NavIconApplications,
  };
  const reference = {
    label: "Reference",
    url: "/reference",
    Icon: NavIconReference,
  };
  const teamsChairperson = {
    label: "Teams",
    Icon: NavIconTeams,
    items: [
      { label: "Teams", url: "/teams" },
      { label: "Finals Teams", url: "/finals-teams" },
      { label: "Past Finals Teams", url: "/past-finals" },
      { label: "Shift Groups", url: "/shift-groups" },
    ],
  };
  const teamsBallkidCaptain = {
    label: "Teams",
    url: "/teams",
    Icon: NavIconTeams,
  };
  const listByName = {
    label: "By Name",
    url: "/list",
    Icon: NavIconRoster,
  };
  const schedule = {
    label: "Schedule",
    Icon: NavIconSchedule,
    items: [
      { label: "Team Schedule", url: "/schedule" },
      { label: "Practice Schedule", url: "/practice-schedule" },
    ],
  };
  const daily = {
    label: "Daily",
    Icon: NavIconSchedule,
    items: [
      ...(group === "chairperson" || isSuperuser
        ? [{ label: "Morning Trivia", url: "/trivia" }]
        : []),
      { label: "Nightly Notes", url: "/nightly-brief" },
    ],
  };
  const postTourney = {
    label: "Post-Tourney",
    url: "/post-tourney",
    Icon: () => <EmojiEventsOutlinedIcon sx={{ fontSize: 21, strokeWidth: 1.3, transform: "scale(0.9)" }} />,
  };
  const tickets = {
    label: "Tickets",
    url: "/tickets",
    Icon: NavIconTickets,
  };
  const ratingsChairperson = {
    label: "Ratings",
    Icon: NavIconRatings,
    items: [
      { label: "Rate By Current Team", url: "/rate-by-team" },
      { label: "Rate By Past Team", url: "/rate-by-past-team" },
      { label: "Rate By Name", url: "/rate-by-name" },
      { label: "View Ratings", url: "/ratings" },
      { label: "View My Ratings", url: "/my-ratings" },
    ],
  };
  const ratingsCaptain = {
    label: "Ratings",
    Icon: NavIconRatings,
    items: [
      { label: "Rate By Current Team", url: "/rate-by-team" },
      { label: "Rate By Past Team", url: "/rate-by-past-team" },
      { label: "Rate By Name", url: "/rate-by-name" },
      { label: "View My Ratings", url: "/my-ratings" },
    ],
  };
  const leaderboards = {
    label: "Leaderboards",
    Icon: () => <EmojiEventsOutlinedIcon sx={{ fontSize: 21, strokeWidth: 1.3, transform: "scale(0.9)" }} />,
    items: [
      { label: "Check-in", url: "/leaderboards/checkin" },
      { label: "Court Time", url: "/leaderboards/court" },
      { label: "Ratings - Ballkid", url: "/leaderboards/ballkid" },
      { label: "Ratings - Captain", url: "/leaderboards/captain" },
    ],
  };
  const adminTools = {
    label: "Admin Tools",
    Icon: () => <BugReportOutlinedIcon sx={{ fontSize: 21, strokeWidth: 1.3, transform: "scale(0.9)" }} />,
    items: [
      { label: "Banners & Alerts", url: "/announcements" },
      { label: "Tournament Settings", url: "/tournament-settings" },
      { label: "Database Query", url: "/database-query" },
      { label: "Debug", url: "/debug" },
    ],
  };

  if (isSuperuser || group === "chairperson") {
    return [applicationsChairperson, list, teamsChairperson, schedule, daily, ratingsChairperson, leaderboards, tickets, reference, adminTools, postTourney];
  }

  switch (group) {
    case "chairperson":
      return [applicationsChairperson, list, teamsChairperson, schedule, daily, ratingsChairperson, leaderboards, tickets, reference, adminTools];
    case "captain":
      return [listByName, teamsBallkidCaptain, schedule, daily, tickets, reference, tryoutReviewCaptain, ratingsCaptain];
    case "ticketing":
      return [tickets];
    default:
      return [listByName, teamsBallkidCaptain, schedule, tickets, reference];
  }
}

function getAccountItems(group, isSuperuser = false) {
  const base = [
    { label: "My Profile", url: "/me", Icon: NavIconProfile },
    { label: "Account Settings", url: "/settings", Icon: NavIconSettings },
  ];
  if (isSuperuser || group === "chairperson") {
    return [
      ...base,
      {
        label: "Feedback",
        url: "/feedback",
        Icon: () => <FeedbackOutlinedIcon sx={{ fontSize: 21, strokeWidth: 1.3, transform: "scale(0.9)" }} />,
      },
    ];
  }
  if (group === "captain" || group === "ballkid") {
    return [
      ...base,
      {
        label: "Feedback",
        url: "/feedback",
        Icon: () => <FeedbackOutlinedIcon sx={{ fontSize: 21, strokeWidth: 1.3, transform: "scale(0.9)" }} />,
      },
    ];
  }
  if (group === "ticketing") {
    return [];
  }
  return base;
}

export default function MobileNavDrawer({ group, isSuperuser = false, setToken, messagingStatus }) {
  const [open, setOpen] = useState(false);
  const [ballkid, setBallkid] = useState(null);
  const [openSections, setOpenSections] = useState({});
  const menuButtonRef = useRef(null);
  const drawerRef = useRef(null);
  const closeButtonRef = useRef(null);
  const location = useLocation();

  const pk = getLocalStorage("ballkid_id");
  const username = getLocalStorage("username");

  const toggleSection = (label) =>
    setOpenSections((s) => ({ ...s, [label]: !s[label] }));

  useEffect(() => {
    if (!pk || !open || group === "ticketing") {
      return;
    }
    api(`/api/get-ballkid/${pk}/${pk}`)
      .then((data) => setBallkid(data))
      .catch((error) => window.alert(error.message));
  }, [pk, open, group]);

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!open) {
      return;
    }

    const drawer = drawerRef.current;
    const trigger = menuButtonRef.current;
    const focusableSelector = [
      'a[href]:not([tabindex="-1"])',
      'button:not([disabled]):not([tabindex="-1"])',
      'input:not([disabled]):not([tabindex="-1"])',
      'select:not([disabled]):not([tabindex="-1"])',
      'textarea:not([disabled]):not([tabindex="-1"])',
      '[tabindex]:not([tabindex="-1"])',
    ].join(", ");

    // Move focus into the modal as soon as it is mounted.
    closeButtonRef.current?.focus();

    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setOpen(false);
        return;
      }

      if (event.key !== "Tab" || !drawer) {
        return;
      }

      const focusable = Array.from(drawer.querySelectorAll(focusableSelector));
      if (focusable.length === 0) {
        event.preventDefault();
        drawer.focus();
        return;
      }

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && (document.activeElement === first || !drawer.contains(document.activeElement))) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (document.activeElement === last || !drawer.contains(document.activeElement))) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      // Return keyboard users to the control that opened the drawer.
      trigger?.focus();
    };
  }, [open]);

  const navSections = useMemo(() => {
    const sections = getNavSections(group, isSuperuser);
    if (messagingStatus?.available && group !== "ticketing") {
      const unread = Number(messagingStatus.unread_count || 0);
      const messagesItem = {
        label: unread ? `Messages (${unread})` : "Messages",
        url: "/messages",
        Icon: ChatBubbleOutlineIcon,
      };
      const scheduleIndex = sections.findIndex((section) => section.label === "Schedule");
      sections.splice(scheduleIndex >= 0 ? scheduleIndex + 1 : 0, 0, messagesItem);
    }
    return sections;
  }, [group, isSuperuser, messagingStatus]);
  const accountItems = useMemo(
    () => getAccountItems(group, isSuperuser),
    [group, isSuperuser]
  );

  const displayName = ballkid
    ? `${ballkid.first_name} ${ballkid.last_name}`
    : username || "Ballcrew";
  const initials = getInitials(
    ballkid?.first_name,
    ballkid?.last_name,
    username
  );
  const meta = formatMeta(ballkid, group);

  const handleLogout = () => {
    setOpen(false);
    // Must run before localStorage.clear(): it reads the auth token first.
    if (group !== "ticketing") {
      removeDeviceSubscriptionOnLogout();
    }
    clearApiCache();
    setToken("");
    localStorage.clear();
  };

  return (
    <>
      <IconButton
        ref={menuButtonRef}
        className="app-navbar-menu-btn"
        disableRipple
        onClick={() => setOpen(true)}
        aria-label="Open menu"
        aria-haspopup="dialog"
        aria-controls="mobile-nav-drawer"
        aria-expanded={open}
      >
        <MenuIcon fontSize="small" />
      </IconButton>

      {open ? (
        <button
          type="button"
          className="mobile-nav-backdrop"
          aria-label="Close menu"
          aria-hidden="true"
          tabIndex={-1}
          onClick={() => setOpen(false)}
        />
      ) : null}

      {open ? (
        <aside
          id="mobile-nav-drawer"
          ref={drawerRef}
          className="mobile-nav-drawer"
          role="dialog"
          aria-modal="true"
          aria-labelledby="mobile-nav-drawer-title"
          tabIndex={-1}
        >
          <div className="mobile-nav-drawer-header">
            <div className="mobile-nav-drawer-user">
              <div className="mobile-nav-drawer-avatar">{initials}</div>
              <div>
                <div id="mobile-nav-drawer-title" className="mobile-nav-drawer-name">
                  {displayName}
                </div>
                <div className="mobile-nav-drawer-meta">{meta}</div>
              </div>
            </div>
            <button
              ref={closeButtonRef}
              type="button"
              className="mobile-nav-drawer-close"
              aria-label="Close"
              onClick={() => setOpen(false)}
            >
              ×
            </button>
          </div>

          <div className="mobile-nav-drawer-body">
            <div className="mobile-nav-section-label">Navigation</div>
            {navSections.map((section) => {
              const Icon = section.Icon;

              // Plain single-link item (like Schedule) — no expand/collapse
              if (section.url) {
                const isOn = pathActive(location.pathname, section);
                return (
                  <Link
                    key={section.label}
                    to={section.url}
                    className={`mobile-nav-category-header mobile-nav-link${
                      isOn ? " is-active" : ""
                    }`}
                    onClick={() => setOpen(false)}
                  >
                    <span className="mobile-nav-item-icon">
                      <Icon />
                    </span>
                    <span className="mobile-nav-category-label">{section.label}</span>
                  </Link>
                );
              }

              // Expandable category
              const isOpen = !!openSections[section.label];
              return (
                <div key={section.label} className="mobile-nav-category">
                  <button
                    type="button"
                    className="mobile-nav-category-header"
                    onClick={() => toggleSection(section.label)}
                    aria-expanded={isOpen}
                  >
                    <span className="mobile-nav-item-icon">
                      <Icon />
                    </span>
                    <span className="mobile-nav-category-label">
                      {section.label}
                    </span>
                    <span
                      className={`mobile-nav-chevron${
                        isOpen ? " is-open" : ""
                      }`}
                      aria-hidden
                    >
                      ⌄
                    </span>
                  </button>
                  {isOpen ? (
                    <div className="mobile-nav-subitems">
                      {section.items.map((item) => {
                        const isOn = pathActive(location.pathname, item);
                        return (
                          <Link
                            key={item.label}
                            to={item.url}
                            className={`mobile-nav-subitem${
                              isOn ? " on" : ""
                            }`}
                            onClick={() => setOpen(false)}
                          >
                            {item.label}
                          </Link>
                        );
                      })}
                    </div>
                  ) : null}
                </div>
              );
            })}

            <div className="mobile-nav-divider" />

            <div className="mobile-nav-section-label">Account</div>
            {accountItems.map((item) => {
              const Icon = item.Icon;
              return (
                <Link
                  key={item.label}
                  to={item.url}
                  className="mobile-nav-item"
                  onClick={() => setOpen(false)}
                >
                  <span className="mobile-nav-item-icon">
                    <Icon />
                  </span>
                  {item.label}
                </Link>
              );
            })}
            <button
              type="button"
              className="mobile-nav-item logout"
              onClick={handleLogout}
            >
              <span className="mobile-nav-item-icon">
                <NavIconLogout />
              </span>
              Log out
            </button>
          </div>
        </aside>
      ) : null}
    </>
  );
}