// 用法：swift cutout.swift 輸入1 輸出1 [輸入2 輸出2 ...]
// macOS Vision 前景去背；一次處理多張，只需編譯一次。平常由 cutout.py 呼叫
import Foundation
import Vision
import CoreImage

let args = Array(CommandLine.arguments.dropFirst())
guard args.count >= 2, args.count % 2 == 0 else { print("用法：swift cutout.swift 輸入 輸出 [輸入 輸出 ...]"); exit(2) }
let ctx = CIContext()
var failed = 0
for i in stride(from: 0, to: args.count, by: 2) {
    let (src, dst) = (args[i], args[i + 1])
    do {
        guard let input = CIImage(contentsOf: URL(fileURLWithPath: src)) else { throw NSError(domain: "讀不到圖", code: 1) }
        let handler = VNImageRequestHandler(ciImage: input)
        let request = VNGenerateForegroundInstanceMaskRequest()
        try handler.perform([request])
        guard let result = request.results?.first else { throw NSError(domain: "找不到主體", code: 1) }
        let buffer = try result.generateMaskedImage(ofInstances: result.allInstances, from: handler, croppedToInstancesExtent: false)
        try ctx.writePNGRepresentation(of: CIImage(cvPixelBuffer: buffer), to: URL(fileURLWithPath: dst), format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
        print("完成 \(dst)")
    } catch {
        failed += 1
        print("失敗 \(src)：\(error)")
    }
}
exit(failed > 0 ? 1 : 0)
