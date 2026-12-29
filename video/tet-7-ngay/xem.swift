// swiftc -O xem.swift -o xem && ./xem video.mp4 thư_mục giây...  — trích ảnh từ MP4 để kiểm tra
import AVFoundation
import ImageIO
@main struct X{static func main() async throws{let a=CommandLine.arguments,s=AVURLAsset(url:URL(fileURLWithPath:a[1]));let v=try await s.loadTracks(withMediaType:.video)[0],au=try await s.loadTracks(withMediaType:.audio)
 print(try await s.load(.duration).seconds,try await v.load(.naturalSize),try await v.load(.nominalFrameRate),"tiếng:",au.count)
 let g=AVAssetImageGenerator(asset:s);g.requestedTimeToleranceBefore = .zero;g.requestedTimeToleranceAfter = .zero;g.maximumSize=CGSize(width:460,height:820)
 for t in a[3...]{let im=try await g.image(at:CMTime(seconds:Double(t)!,preferredTimescale:600)).image;let d=CGImageDestinationCreateWithURL(URL(fileURLWithPath:a[2]+"/"+String(format:"%06.2f",Double(t)!)+".png") as CFURL,"public.png" as CFString,1,nil)!;CGImageDestinationAddImage(d,im,nil);CGImageDestinationFinalize(d)}}}
