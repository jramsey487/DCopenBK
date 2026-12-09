import React from "react";

import { Banners } from "../Utils";
import PracticeScheduleEmbed from "./PracticeScheduleEmbed";
import "./schedule-mobile.css";
import "../teams/teams-page.css";

export default function PracticeSchedulePage() {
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
