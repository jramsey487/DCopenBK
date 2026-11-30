import React from "react";
import { render, screen, waitFor, act } from "@testing-library/react";

import { clearApiCache, useApi } from "./api";

function ApiValue() {
  const { data } = useApi("/api/session-data");
  return <div>{data ? data.value : "No session data"}</div>;
}

const response = (value) => ({
  ok: true,
  status: 200,
  text: () => Promise.resolve(JSON.stringify({ value })),
});

beforeEach(() => {
  clearApiCache();
  localStorage.setItem("token", JSON.stringify("session-token"));
  global.fetch = jest.fn();
});

test("clearing session cache removes mounted hook data and reloads for the new session", async () => {
  fetch
    .mockResolvedValueOnce(response("previous account"))
    .mockResolvedValueOnce(response("current account"));

  render(<ApiValue />);

  await waitFor(() => {
    expect(screen.getByText("previous account")).toBeInTheDocument();
  });

  act(() => {
    clearApiCache();
  });

  await waitFor(() => {
    expect(screen.getByText("current account")).toBeInTheDocument();
  });
  expect(fetch).toHaveBeenCalledTimes(2);
});

test("an older hook response cannot overwrite the new session after cache reset", async () => {
  let resolveOld;
  const oldFetch = new Promise((resolve) => {
    resolveOld = () => resolve(response("stale previous account"));
  });
  let resolveFresh;
  const freshFetch = new Promise((resolve) => {
    resolveFresh = () => resolve(response("fresh current account"));
  });
  fetch.mockReturnValueOnce(oldFetch).mockReturnValueOnce(freshFetch);

  render(<ApiValue />);
  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));

  act(() => {
    clearApiCache();
  });
  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));

  await act(async () => {
    resolveFresh();
  });
  await waitFor(() => {
    expect(screen.getByText("fresh current account")).toBeInTheDocument();
  });

  await act(async () => {
    resolveOld();
  });
  expect(screen.getByText("fresh current account")).toBeInTheDocument();
  expect(screen.queryByText("stale previous account")).not.toBeInTheDocument();
});
