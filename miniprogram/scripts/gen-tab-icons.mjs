import fs from 'node:fs'
import path from 'node:path'
import zlib from 'node:zlib'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const outDir = path.resolve(__dirname, '../src/static/tab')
const SIZE = 81

function crc32(buf) {
  let c = ~0 >>> 0
  for (let i = 0; i < buf.length; i += 1) {
    c ^= buf[i]
    for (let k = 0; k < 8; k += 1) {
      c = (c >>> 1) ^ (0xedb88320 & -(c & 1))
    }
  }
  return (~c) >>> 0
}

function chunk(type, data) {
  const typeBuf = Buffer.from(type)
  const len = Buffer.alloc(4)
  len.writeUInt32BE(data.length, 0)
  const crc = Buffer.alloc(4)
  crc.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0)
  return Buffer.concat([len, typeBuf, data, crc])
}

function inCircle(x, y, cx, cy, r) {
  const dx = x - cx
  const dy = y - cy
  return dx * dx + dy * dy <= r * r
}

function pointInTri(px, py, ax, ay, bx, by, cx, cy) {
  const v0x = cx - ax
  const v0y = cy - ay
  const v1x = bx - ax
  const v1y = by - ay
  const v2x = px - ax
  const v2y = py - ay
  const dot00 = v0x * v0x + v0y * v0y
  const dot01 = v0x * v1x + v0y * v1y
  const dot02 = v0x * v2x + v0y * v2y
  const dot11 = v1x * v1x + v1y * v1y
  const dot12 = v1x * v2x + v1y * v2y
  const denom = dot00 * dot11 - dot01 * dot01
  if (!denom) return false
  const inv = 1 / denom
  const u = (dot11 * dot02 - dot01 * dot12) * inv
  const v = (dot00 * dot12 - dot01 * dot02) * inv
  return u >= 0 && v >= 0 && u + v <= 1
}

function inRoundRect(x, y, l, t, w, h, rad) {
  const rgt = l + w
  const bot = t + h
  if (x < l || y < t || x > rgt || y > bot) return false
  const cx = x < l + rad ? l + rad : x > rgt - rad ? rgt - rad : x
  const cy = y < t + rad ? t + rad : y > bot - rad ? bot - rad : y
  const dx = x - cx
  const dy = y - cy
  return dx * dx + dy * dy <= rad * rad
}

function inHeart(x, y) {
  const cx = 40.5
  const top = 31
  const left = inCircle(x, y, cx - 10, top, 12.5)
  const right = inCircle(x, y, cx + 10, top, 12.5)
  const tri = pointInTri(x, y, cx - 21, top + 4, cx + 21, top + 4, cx, top + 34)
  return left || right || tri
}

function inBubble(x, y) {
  const body = inRoundRect(x, y, 16, 18, 48, 34, 12)
  const tail = pointInTri(x, y, 22, 48, 38, 48, 20, 64)
  return body || tail
}

function inPerson(x, y) {
  const head = inCircle(x, y, 40.5, 26, 12)
  const body = inCircle(x, y, 40.5, 62, 18) && y > 40 && y < 74
  return head || body
}

function inRing(x, y) {
  const dx = x - 40.5
  const dy = y - 46
  const dist = Math.sqrt(dx * dx + dy * dy)
  const band = dist <= 16.5 && dist >= 10.5
  const gem = Math.abs(x - 40.5) / 7 + Math.abs(y - 24) / 9 <= 1
  return band || gem
}

const SHAPES = {
  discovery: inHeart,
  message: inBubble,
  matchmaker: inRing,
  mine: inPerson,
}

function cover(draw, x, y) {
  let hits = 0
  const steps = [0.25, 0.75]
  for (const oy of steps) {
    for (const ox of steps) {
      if (draw(x + ox, y + oy)) hits += 1
    }
  }
  return hits / 4
}

function png(draw, rgb) {
  const raw = Buffer.alloc((SIZE * 4 + 1) * SIZE)
  for (let y = 0; y < SIZE; y += 1) {
    const row = y * (SIZE * 4 + 1)
    raw[row] = 0
    for (let x = 0; x < SIZE; x += 1) {
      const alpha = cover(draw, x, y)
      const i = row + 1 + x * 4
      raw[i] = rgb[0]
      raw[i + 1] = rgb[1]
      raw[i + 2] = rgb[2]
      raw[i + 3] = Math.round(alpha * 255)
    }
  }
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(SIZE, 0)
  ihdr.writeUInt32BE(SIZE, 4)
  ihdr[8] = 8
  ihdr[9] = 6
  const idat = zlib.deflateSync(raw)
  return Buffer.concat([
    sig,
    chunk('IHDR', ihdr),
    chunk('IDAT', idat),
    chunk('IEND', Buffer.alloc(0)),
  ])
}

fs.mkdirSync(outDir, { recursive: true })
const inactive = [168, 138, 130]
const active = [225, 29, 72]
for (const name of Object.keys(SHAPES)) {
  fs.writeFileSync(path.join(outDir, `${name}.png`), png(SHAPES[name], inactive))
  fs.writeFileSync(path.join(outDir, `${name}-on.png`), png(SHAPES[name], active))
}
console.log('tab icons written to', outDir)
