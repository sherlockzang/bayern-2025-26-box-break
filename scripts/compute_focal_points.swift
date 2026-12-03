import Foundation
import Vision
import ImageIO
import CoreGraphics

let args = CommandLine.arguments
if args.count < 2 {
    fputs("Usage: swift compute_focal_points.swift <cards_dir>\n", stderr)
    exit(1)
}

let cardsDir = URL(fileURLWithPath: args[1], isDirectory: true)
let fm = FileManager.default
let files = try fm.contentsOfDirectory(at: cardsDir, includingPropertiesForKeys: nil)
    .filter { $0.pathExtension.lowercased() == "jpg" }
    .sorted { $0.lastPathComponent < $1.lastPathComponent }

var results: [[String: Any]] = []

for fileURL in files {
    guard let src = CGImageSourceCreateWithURL(fileURL as CFURL, nil),
          let cgImg = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
        continue
    }
    let w = Double(cgImg.width)
    let h = Double(cgImg.height)

    let faceReq = VNDetectFaceRectanglesRequest()
    let salReq = VNGenerateAttentionBasedSaliencyImageRequest()
    let handler = VNImageRequestHandler(cgImage: cgImg, options: [:])
    do {
        try handler.perform([faceReq, salReq])
    } catch {
        fputs("Vision error on \(fileURL.lastPathComponent): \(error)\n", stderr)
    }

    var cx = 0.5
    var cy = 0.25
    var method = "fallback"

    let faces = (faceReq.results ?? []).filter { $0.boundingBox.width * $0.boundingBox.height >= 0.0035 }
    if !faces.isEmpty {
        let sorted = faces.sorted {
            ($0.boundingBox.width * $0.boundingBox.height) > ($1.boundingBox.width * $1.boundingBox.height)
        }
        let maxArea = Double(sorted[0].boundingBox.width * sorted[0].boundingBox.height)
        let secondArea = sorted.count > 1 ? Double(sorted[1].boundingBox.width * sorted[1].boundingBox.height) : 0.0

        if sorted.count == 1 || maxArea >= 1.65 * secondArea {
            let b = sorted[0].boundingBox
            cx = Double(b.midX)
            cy = 1.0 - Double(b.midY)
            method = "face-primary"
        } else {
            let mainFaces = sorted.filter { Double($0.boundingBox.width * $0.boundingBox.height) >= 0.45 * maxArea }.prefix(3)
            var sumW = 0.0
            var sx = 0.0
            var sy = 0.0
            for f in mainFaces {
                let area = Double(f.boundingBox.width * f.boundingBox.height)
                sx += Double(f.boundingBox.midX) * area
                sy += (1.0 - Double(f.boundingBox.midY)) * area
                sumW += area
            }
            if sumW > 0 {
                cx = sx / sumW
                cy = sy / sumW
                method = "face-group"
            }
        }
    } else if let sal = salReq.results?.first, let objs = sal.salientObjects, !objs.isEmpty {
        let best = objs.sorted {
            ($0.boundingBox.width * $0.boundingBox.height) > ($1.boundingBox.width * $1.boundingBox.height)
        }[0]
        cx = Double(best.boundingBox.midX)
        cy = 1.0 - Double(best.boundingBox.midY)
        method = "saliency"
    }

    results.append([
        "file": fileURL.lastPathComponent,
        "w": Int(w),
        "h": Int(h),
        "cx": round(cx * 10000) / 10000,
        "cy": round(cy * 10000) / 10000,
        "method": method
    ])
}

let jsonData = try JSONSerialization.data(withJSONObject: results, options: [.prettyPrinted])
if let str = String(data: jsonData, encoding: .utf8) {
    print(str)
}
