import { vi } from "vitest";
import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

import MobileNavDrawer from "./MobileNavDrawer";

vi.mock("./Utils", () => ({
  getLocalStorage: vi.fn(() => null),
}));

vi.mock("./pushLogout", () => ({
  removeDeviceSubscriptionOnLogout: vi.fn(),
}));

vi.mock("./api", () => ({
  api: vi.fn(),
  clearApiCache: vi.fn(),
}));

function renderDrawer(group = "ballkid", isSuperuser = false) {
  return render(
    <MemoryRouter>
      <MobileNavDrawer
        group={group}
        isSuperuser={isSuperuser}
        setToken={vi.fn()}
      />
    </MemoryRouter>
  );
}

function openDrawer() {
  fireEvent.click(screen.getByRole("button", { name: "Open menu" }));
}

function openDailyMenu() {
  openDrawer();
  fireEvent.click(screen.getByRole("button", { name: /Daily/ }));
}

test("moves focus into the drawer, traps Tab, and restores focus on Escape", () => {
  renderDrawer();

  const trigger = screen.getByRole("button", { name: "Open menu" });
  trigger.focus();
  fireEvent.click(trigger);

  const closeButton = screen.getByRole("button", { name: "Close", exact: true });
  const logoutButton = screen.getByRole("button", { name: "Log out" });

  expect(closeButton).toHaveFocus();

  fireEvent.keyDown(closeButton, { key: "Tab", shiftKey: true });
  expect(logoutButton).toHaveFocus();

  fireEvent.keyDown(logoutButton, { key: "Tab" });
  expect(closeButton).toHaveFocus();

  fireEvent.keyDown(closeButton, { key: "Escape" });
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
});

test("shows Nightly Notes before Morning Meeting in the mobile Daily menu", () => {
  renderDrawer("chairperson");
  openDailyMenu();

  const dailyCategory = screen.getByRole("button", { name: /Daily/ }).parentElement;
  const dailyLabels = within(dailyCategory).getAllByRole("link").map((link) => link.textContent);

  expect(dailyLabels).toEqual(["Nightly Notes", "Morning Meeting"]);
  expect(screen.queryByText("Morning Trivia")).not.toBeInTheDocument();
});

test("shows Morning Meeting for superusers even when their group is not chairperson", () => {
  renderDrawer("ballkid", true);
  openDailyMenu();

  expect(screen.getByRole("link", { name: "Nightly Notes" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Morning Meeting" })).toBeInTheDocument();
});
