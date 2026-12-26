import { vi } from "vitest";
import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { api } from "../api";

vi.mock("../Utils", () => ({
  getLocalStorage: () => null,
  getToday: () => "07/20/2026",
  dayHourToStr: () => "9 AM",
  isCurrentScheduleSlot: () => false,
  isHalfHourSlot: () => false,
  ConfirmDialog: () => null,
}));

vi.mock("../api", () => ({
  api: vi.fn(),
}));

vi.mock("./ScheduleDateControls", () => ({
  default: () => null,
}));
vi.mock("./ShiftHourButtons", () => ({
  default: () => null,
}));
vi.mock("../teams/TeamsChairpersonShared", () => ({
  TeamsChairpersonPageHeader: ({ title, toolbar }) => (
    <header>
      <h1>{title}</h1>
      {toolbar}
    </header>
  ),
}));

import ScheduleMobileView from "./ScheduleMobileView";

beforeEach(() => {
  api.mockResolvedValue([]);
});

describe("ScheduleMobileView team roster dialog", () => {
  test("keeps the closed dialog close button out of the tab order", () => {
    const { container } = render(
      <ScheduleMobileView
        shifts={[{ start: 9, court: "Court 1", team: 1 }]}
        date="07/20/2026"
        setDate={jest.fn()}
      />
    );

    const closeButton = container.querySelector(".sheet-close");
    expect(closeButton).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "1" }));

    expect(closeButton).toBeEnabled();
    expect(container.querySelector(".schedule-sheet")).toHaveAttribute(
      "aria-hidden",
      "false"
    );
  });

  test("disables the close button again after the dialog closes", () => {
    const { container } = render(
      <ScheduleMobileView
        shifts={[{ start: 9, court: "Court 1", team: 1 }]}
        date="07/20/2026"
        setDate={jest.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "1" }));
    const closeButton = container.querySelector(".sheet-close");
    fireEvent.click(closeButton);

    expect(closeButton).toBeDisabled();
    expect(container.querySelector(".schedule-sheet")).toHaveAttribute(
      "aria-hidden",
      "true"
    );
  });
});
