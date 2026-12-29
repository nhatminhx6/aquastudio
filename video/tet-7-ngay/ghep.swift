// swiftc -O ghep.swift -o ghep && ./ghep <thư mục khung> <tiếng.m4a> <ra.mp4>
import AVFoundation
import ImageIO
@main struct Ghep{static func main() async throws{
 let a=CommandLine.arguments,fm=FileManager.default,ra=URL(fileURLWithPath:a[3]),tam=URL(fileURLWithPath:a[1]).deletingLastPathComponent().appendingPathComponent("cam.mp4")
 try? fm.removeItem(at:tam);try? fm.removeItem(at:ra)
 let F=try fm.contentsOfDirectory(atPath:a[1]).filter{$0.hasSuffix(".jpg")}.sorted(),W=1080,H=1920
 let w=try AVAssetWriter(outputURL:tam,fileType:.mp4)
 let i=AVAssetWriterInput(mediaType:.video,outputSettings:[AVVideoCodecKey:AVVideoCodecType.h264,AVVideoWidthKey:W,AVVideoHeightKey:H,AVVideoColorPropertiesKey:[AVVideoColorPrimariesKey:AVVideoColorPrimaries_ITU_R_709_2,AVVideoTransferFunctionKey:AVVideoTransferFunction_ITU_R_709_2,AVVideoYCbCrMatrixKey:AVVideoYCbCrMatrix_ITU_R_709_2],AVVideoCompressionPropertiesKey:[AVVideoAverageBitRateKey:12_000_000,AVVideoProfileLevelKey:AVVideoProfileLevelH264HighAutoLevel,AVVideoMaxKeyFrameIntervalKey:60]])
 let p=AVAssetWriterInputPixelBufferAdaptor(assetWriterInput:i,sourcePixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,kCVPixelBufferWidthKey as String:W,kCVPixelBufferHeightKey as String:H])
 w.add(i);w.startWriting();w.startSession(atSourceTime:.zero);let cs=CGColorSpace(name:CGColorSpace.sRGB)!
 for(n,f)in F.enumerated(){while !i.isReadyForMoreMediaData{try await Task.sleep(nanoseconds:2_000_000)}
  autoreleasepool{var q:CVPixelBuffer?;CVPixelBufferPoolCreatePixelBuffer(nil,p.pixelBufferPool!,&q);let b=q!
   let s=CGImageSourceCreateWithURL(URL(fileURLWithPath:a[1]+"/"+f) as CFURL,nil)!,im=CGImageSourceCreateImageAtIndex(s,0,nil)!
   CVPixelBufferLockBaseAddress(b,[]);let c=CGContext(data:CVPixelBufferGetBaseAddress(b),width:W,height:H,bitsPerComponent:8,bytesPerRow:CVPixelBufferGetBytesPerRow(b),space:cs,bitmapInfo:CGImageAlphaInfo.premultipliedFirst.rawValue|CGBitmapInfo.byteOrder32Little.rawValue)!
   c.draw(im,in:CGRect(x:0,y:0,width:W,height:H));CVPixelBufferUnlockBaseAddress(b,[]);if !p.append(b,withPresentationTime:CMTime(value:Int64(n),timescale:30)){fatalError("\(w.error!)")}}}
 i.markAsFinished();await w.finishWriting()
 let k=AVMutableComposition();for(u,m)in[(tam,AVMediaType.video),(URL(fileURLWithPath:a[2]),.audio)]{let s=AVURLAsset(url:u),t=try await s.loadTracks(withMediaType:m)[0],d=try await s.load(.duration);try k.addMutableTrack(withMediaType:m,preferredTrackID:kCMPersistentTrackID_Invalid)!.insertTimeRange(CMTimeRange(start:.zero,duration:min(d,CMTime(value:Int64(F.count),timescale:30))),of:t,at:.zero)}
 let e=AVAssetExportSession(asset:k,presetName:AVAssetExportPresetPassthrough)!;e.outputURL=ra;e.outputFileType = .mp4;e.shouldOptimizeForNetworkUse=true;await e.export();if e.status != .completed{fatalError("\(String(describing:e.error))")}
 try? fm.removeItem(at:tam)}}
