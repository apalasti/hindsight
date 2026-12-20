import { describe, expect, it } from "vitest";
import { parseRef } from "@/review/ref";

describe("parseRef", () => {
  it.each([
    ["move:Qc7", ["Qc7"]],
    ["move:a5,Bb3,a4", ["a5", "Bb3", "a4"]],
    ["move:Rxe4+", ["Rxe4+"]],
    ["move:Qxf2#", ["Qxf2#"]],
    ["move:e8=Q+", ["e8=Q+"]],
    ["move:O-O-O", ["O-O-O"]],
    ["move:Qxf2%23", ["Qxf2#"]],
    ["move:e8%3DQ", ["e8=Q"]],
  ])("reads %s as a path", (href, sans) => {
    expect(parseRef(href)).toEqual({ kind: "path", sans });
  });

  it("reads a game move", () => {
    expect(parseRef("move:@game:21")).toEqual({ kind: "game", ply: 21 });
  });

  it("reads a square", () => {
    expect(parseRef("sq:e4")).toEqual({ kind: "square", square: "e4" });
  });

  it.each([
    "move:",
    "move:a5,,a4",
    "move:Zz9",
    "move:@game:",
    "move:@game:-1",
    "move:@game:x",
    "sq:i9",
    "sq:e44",
    "https://x.org",
    "mailto:a@b",
    "foo",
    "move:%E0%A4%A",
  ])("gives nothing for %s", (href) => {
    expect(parseRef(href)).toBeNull();
  });
});
