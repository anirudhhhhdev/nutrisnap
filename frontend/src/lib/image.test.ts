import { describe, expect, it } from "vitest";
import { bigEnough, boxFrom, prepareImage, targetSize } from "./image";

describe("image helpers", () => {
  it("shrinks to a 512 px short side and never enlarges", () => {
    expect(targetSize(4032, 3024)).toEqual([683, 512]);
    expect(targetSize(3024, 4032)).toEqual([512, 683]);
    expect(targetSize(300, 200)).toEqual([300, 200]);
  });
  it("makes a box from any drag direction and clamps it to the photo", () => {
    expect(boxFrom(0.9, 1.4, 0.2, 0.1)).toEqual([0.2, 0.1, 0.9, 1]);
    expect(bigEnough([0.1, 0.1, 0.12, 0.9])).toBe(false);
  });
  it("sends the original when the browser can't decode it", async () => {
    const f = new File(["x"], "a.heic", { type: "image/heic" });
    expect(await prepareImage(f)).toBe(f);
  });
});
