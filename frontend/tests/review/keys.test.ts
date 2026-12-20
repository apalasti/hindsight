import { describe, expect, it } from "vitest";
import { keyAction } from "@/review/keys";

const press = (
  key: string,
  extra: Partial<Parameters<typeof keyAction>[0]> = {},
) =>
  keyAction({
    key,
    target: null,
    metaKey: false,
    ctrlKey: false,
    altKey: false,
    ...extra,
  });

describe("keyAction", () => {
  it.each([
    ["Home", { type: "nav", to: "start" }],
    ["ArrowLeft", { type: "nav", to: "back" }],
    ["ArrowRight", { type: "nav", to: "forward" }],
    ["End", { type: "nav", to: "end" }],
    ["f", { type: "flip" }],
  ])("%s maps to its action", (key, action) => {
    expect(press(key)).toEqual(action);
  });

  it("ignores other keys", () => {
    expect(press("x")).toBeNull();
    expect(press("ArrowUp")).toBeNull();
  });

  it("ignores a key with a modifier", () => {
    expect(press("f", { metaKey: true })).toBeNull();
    expect(press("ArrowLeft", { altKey: true })).toBeNull();
    expect(press("Home", { ctrlKey: true })).toBeNull();
  });

  it.each([
    [{ tagName: "INPUT" }],
    [{ tagName: "TEXTAREA" }],
    [{ tagName: "SELECT" }],
    [{ tagName: "DIV", isContentEditable: true }],
  ])("ignores a key typed into %o", (target) => {
    const typing = { target: target as unknown as EventTarget };
    expect(press("f", typing)).toBeNull();
    expect(press("ArrowLeft", typing)).toBeNull();
  });
});
