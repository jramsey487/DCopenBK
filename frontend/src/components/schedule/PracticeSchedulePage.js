import React, { useEffect } from "react";

import { Banners } from "../Utils";
import PracticeScheduleEmbed from "./PracticeScheduleEmbed";
import "./schedule-mobile.css";
import "../teams/teams-page.css";

export default function PracticeSchedulePage() {
  useEffect(() => {
    const previousTitle = document.title;
    document.title = "Player Practice | Mubadala DC Open Ballcrew";

    return () => {
      document.title = previousTitle;
    };
  }, []);

  return (
    <>
      <Banners />
      <div className="schedule-page-shell teams-page-shell">
        <div className="page schedule-page ballkid-list-page teams-chairperson-page">
          <PracticeScheduleEmbed />
        </div>
      </div>
    </>
  );
}
