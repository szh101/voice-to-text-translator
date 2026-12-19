// 画 MicSender 的图标，输出 1024×1024 PNG。用法：swift make_icon.swift <输出.png>
// build.sh 不会自动跑它；改了图标后手动运行 make_icon.sh 重新生成 AppIcon.icns。

import AppKit

let size = 1024
let space = CGColorSpaceCreateDeviceRGB()
let ctx = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0,
                    space: space, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!

func color(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 1) -> CGColor {
    CGColor(colorSpace: space, components: [r / 255, g / 255, b / 255, a])!
}

// 底板：macOS 图标网格，824 见方，四周留白
let body = CGRect(x: 100, y: 100, width: 824, height: 824)
let bodyPath = CGPath(roundedRect: body, cornerWidth: 186, cornerHeight: 186, transform: nil)

ctx.saveGState()
ctx.setShadow(offset: CGSize(width: 0, height: -10), blur: 24, color: color(0, 0, 0, 0.3))
ctx.addPath(bodyPath)
ctx.setFillColor(color(20, 110, 220))
ctx.fillPath()
ctx.restoreGState()

ctx.saveGState()
ctx.addPath(bodyPath)
ctx.clip()
let gradient = CGGradient(colorsSpace: space,
                          colors: [color(64, 196, 255), color(36, 99, 235), color(76, 50, 200)] as CFArray,
                          locations: [0, 0.55, 1])!
ctx.drawLinearGradient(gradient, start: CGPoint(x: 200, y: 924), end: CGPoint(x: 824, y: 100), options: [])
ctx.restoreGState()

// 麦克风
let white = color(255, 255, 255)
let micX: CGFloat = 400
ctx.setFillColor(white)
ctx.addPath(CGPath(roundedRect: CGRect(x: micX - 90, y: 432, width: 180, height: 300),
                   cornerWidth: 90, cornerHeight: 90, transform: nil))
ctx.fillPath()

ctx.setStrokeColor(white)
ctx.setLineWidth(38)
ctx.setLineCap(.round)
// 托架：两侧短竖线 + 下半圆
ctx.move(to: CGPoint(x: micX - 150, y: 560))
ctx.addLine(to: CGPoint(x: micX - 150, y: 522))
ctx.addArc(center: CGPoint(x: micX, y: 522), radius: 150, startAngle: .pi, endAngle: 2 * .pi, clockwise: false)
ctx.addLine(to: CGPoint(x: micX + 150, y: 560))
ctx.strokePath()
// 立柱和底座
ctx.move(to: CGPoint(x: micX, y: 372))
ctx.addLine(to: CGPoint(x: micX, y: 292))
ctx.move(to: CGPoint(x: micX - 85, y: 292))
ctx.addLine(to: CGPoint(x: micX + 85, y: 292))
ctx.strokePath()

// 向右发出的声波
let waveCenter = CGPoint(x: 470, y: 582)
let spread: CGFloat = .pi * 0.22
for (radius, alpha) in [(CGFloat(190), CGFloat(1.0)), (CGFloat(268), CGFloat(0.6))] {
    ctx.setStrokeColor(color(255, 255, 255, alpha))
    ctx.addArc(center: waveCenter, radius: radius, startAngle: -spread, endAngle: spread, clockwise: false)
    ctx.strokePath()
}

let image = ctx.makeImage()!
let rep = NSBitmapImageRep(cgImage: image)
let output = URL(fileURLWithPath: CommandLine.arguments[1])
try rep.representation(using: .png, properties: [:])!.write(to: output)
