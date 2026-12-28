import sharp from "sharp";
import fs from "node:fs/promises";
const dir = "public/welcome/performance";
await fs.mkdir(dir, { recursive: true });
for (let i = 1; i <= 184; i++)
  await sharp("build/v9/gate" + String(i).padStart(3, "0") + ".png")
    .webp({ quality: 89 })
    .toFile(dir + "/" + i + ".webp");
