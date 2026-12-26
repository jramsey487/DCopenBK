import "@testing-library/jest-dom";
import { vi } from "vitest";

// Keep existing Jest-style test helpers working during the runner migration.
globalThis.jest = vi;
