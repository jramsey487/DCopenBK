import { TARGET_NUM_BALLKIDS_PER_TEAM } from "../Consts";

export function getTeamOperationalSummary(assigned, teams, nextShifts) {
  const assignedRows = Array.isArray(assigned) ? assigned : [];
  const teamRows = Array.isArray(teams) ? teams : [];
  const shiftRows = Array.isArray(nextShifts) ? nextShifts : [];

  const activeTeams = teamRows
    .map((team) => ({
      team,
      count: assignedRows.filter((ballkid) => ballkid.current_team === team).length,
    }))
    .filter((row) => row.count > 0);

  return {
    belowTarget: activeTeams.filter(
      (row) => row.count < TARGET_NUM_BALLKIDS_PER_TEAM
    ),
    withoutUpcomingShift: activeTeams
      .filter((row) => !shiftRows.some((shift) => shift.team === row.team))
      .map((row) => row.team),
  };
}
