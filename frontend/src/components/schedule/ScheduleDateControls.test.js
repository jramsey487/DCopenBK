import { vi } from "vitest";
import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";

vi.mock("../Utils", () => ({
  getToday: () => "07/20/2026",
}));

import ScheduleDateControls from "./ScheduleDateControls";

describe("ScheduleDateControls calendar accessibility", () => {
  test("moves focus into the calendar and restores it after Escape", () => {
    render(<ScheduleDateControls date="07/20/2026" setDate={jest.fn()} />);

    const dateButton = screen.getByRole("button", {
      name: "Choose date, Mon Jul 20",
    });
    dateButton.focus();
    fireEvent.click(dateButton);

    const selectedDay = screen.getByRole("button", {
      name: "Monday, July 20, 2026",
    });

    expect(selectedDay).toHaveFocus();
    expect(selectedDay).toHaveAttribute("aria-pressed", "true");

    fireEvent.keyDown(document, { key: "Escape" });

    expect(screen.queryByRole("dialog", { name: "Choose date" })).not.toBeInTheDocument();
    expect(dateButton).toHaveFocus();
    expect(dateButton).toHaveAttribute("aria-expanded", "false");
  });

  test("allows selecting a date and reports it to the parent", () => {
    const setDate = jest.fn();
    render(<ScheduleDateControls date="07/20/2026" setDate={setDate} />);

    fireEvent.click(
      screen.getByRole("button", { name: "Choose date, Mon Jul 20" })
    );

    fireEvent.click(
      screen.getByRole("button", { name: "Tuesday, July 21, 2026" })
    );

    expect(setDate).toHaveBeenCalledWith("07/21/2026");
  });
});
