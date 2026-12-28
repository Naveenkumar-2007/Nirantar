import sharp from "sharp";
import { mkdir, access } from "node:fs/promises";
import { setTimeout as wait } from "node:timers/promises";
await mkdir("public/welcome/camera", { recursive: true });
const portraits = process.argv.includes("--portrait");
for (let i = portraits ? 88 : 0; i < 128; i++) {
  const source = portraits ? "build/v8/p" + i + ".png" : "build/v6/master" + String(i).padStart(3, "0") + ".png";
  for (
    let t = 0;
    !(await access(source).then(
      () => true,
      () => false,
    ));
    t++
  ) {
    if (t > 180) throw Error(source);
    await wait(1000);
  }
  await wait(150);
  await sharp(source)
    .webp({ quality: 88 })
    .toFile("public/welcome/camera/" + i + ".webp");
}
