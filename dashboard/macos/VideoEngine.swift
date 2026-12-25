import AVFoundation
import AppKit
import CoreImage

/// Mirrors the JSON saved by aquaintel/video.py.
struct VideoProject: Codable {
    struct Clip: Codable, Equatable { var path:String; var start:Double; var end:Double; var speed:Double; var muted:Bool; var look=Look() }
    struct Caption: Codable { var name="", size="", price="", contact="", style="card", position="bottom", logo="" }
    struct Music: Codable { var path="", volume=0.5 }
    var ratio="9:16", fit="fill"
    var clips=[Clip]()
    var caption=Caption(), music=Music()
    var volume=1.0
    var watermark=false

    var canvas:CGSize {
        switch ratio {
        case "1:1": return CGSize(width:1080,height:1080)
        case "16:9": return CGSize(width:1920,height:1080)
        default: return CGSize(width:1080,height:1920)
        }
    }
}

struct VideoError: LocalizedError {
    let errorDescription:String?
    init(_ text:String) {errorDescription=text}
}

/// HDR footage is relabelled BT.709 inside the composition so AVFoundation passes its frames through
/// untouched. Left alone, playback, stills and export each tone-map the same frame differently.
/// The compositor then restores the real meaning and converts once, the same way everywhere.
struct FootageColor: @unchecked Sendable {
    enum Kind {case sdr,hlg,pq}
    private(set) var kind=Kind.sdr
    private(set) var relabel=[(CMFormatDescription,CMFormatDescription)]()

    init(_ track:AVAssetTrack) async throws {
        for format in try await track.load(.formatDescriptions) {
            guard var tags=CMFormatDescriptionGetExtensions(format) as? [String:Any] else {continue}
            let transfer=tags[kCMFormatDescriptionExtension_TransferFunction as String] as? String
            if transfer==kCMFormatDescriptionTransferFunction_ITU_R_2100_HLG as String {kind = .hlg}
            else if transfer==kCMFormatDescriptionTransferFunction_SMPTE_ST_2084_PQ as String {kind = .pq}
            else {continue}
            tags[kCMFormatDescriptionExtension_ColorPrimaries as String]=kCMFormatDescriptionColorPrimaries_ITU_R_709_2
            tags[kCMFormatDescriptionExtension_TransferFunction as String]=kCMFormatDescriptionTransferFunction_ITU_R_709_2
            tags[kCMFormatDescriptionExtension_YCbCrMatrix as String]=kCMFormatDescriptionYCbCrMatrix_ITU_R_709_2
            // Dolby Vision metadata would still trigger a conversion.
            let atoms=kCMFormatDescriptionExtension_SampleDescriptionExtensionAtoms as String
            if var boxes=tags[atoms] as? [String:Any] {
                for name in ["dvcC","dvvC","dvwC","amve","mdcv","clli"] {boxes[name]=nil}
                tags[atoms]=boxes
            }
            for key in [kCMFormatDescriptionExtension_MasteringDisplayColorVolume,kCMFormatDescriptionExtension_ContentLightLevelInfo] {tags[key as String]=nil}
            tags["AmbientViewingEnvironment"]=nil
            var copy:CMFormatDescription?
            let size=CMVideoFormatDescriptionGetDimensions(format)
            CMVideoFormatDescriptionCreate(allocator:nil,codecType:CMFormatDescriptionGetMediaSubType(format),width:size.width,height:size.height,
                                           extensions:tags as CFDictionary,formatDescriptionOut:&copy)
            guard let copy else {throw VideoError("Không đọc được màu HDR của clip.")}
            relabel.append((format,copy))
        }
    }

    func picture(_ buffer:CVPixelBuffer)->CIImage {
        guard kind != .sdr else {return CIImage(cvPixelBuffer:buffer)}
        CVBufferSetAttachment(buffer,kCVImageBufferColorPrimariesKey,kCVImageBufferColorPrimaries_ITU_R_2020,.shouldPropagate)
        CVBufferSetAttachment(buffer,kCVImageBufferYCbCrMatrixKey,kCVImageBufferYCbCrMatrix_ITU_R_2020,.shouldPropagate)
        // An HLG signal is designed to be shown directly on an SDR screen; PQ needs real tone mapping.
        CVBufferSetAttachment(buffer,kCVImageBufferTransferFunctionKey,kind == .hlg ? kCVImageBufferTransferFunction_ITU_R_709_2
            : kCVImageBufferTransferFunction_SMPTE_ST_2084_PQ,.shouldPropagate)
        CVBufferRemoveAttachment(buffer,kCVImageBufferCGColorSpaceKey)
        return CIImage(cvPixelBuffer:buffer,options:kind == .pq ? [.toneMapHDRtoSDR:true] : [:])
    }
}

final class FrameInstruction: NSObject, AVVideoCompositionInstructionProtocol {
    let timeRange:CMTimeRange
    let enablePostProcessing=false
    let containsTweening=true
    let requiredSourceTrackIDs:[NSValue]?
    let passthroughTrackID=kCMPersistentTrackID_Invalid
    let track:CMPersistentTrackID
    let transform:CGAffineTransform
    let grade:Grade
    let blur:Bool
    let compare:Bool
    let origin:FootageColor
    let overlay:CIImage?
    init(range:CMTimeRange,track:CMPersistentTrackID,transform:CGAffineTransform,grade:Grade,blur:Bool,compare:Bool,origin:FootageColor,overlay:CIImage?) {
        timeRange=range
        self.track=track
        self.transform=transform
        self.grade=grade
        self.blur=blur
        self.compare=compare
        self.origin=origin
        self.overlay=overlay
        requiredSourceTrackIDs=[NSNumber(value:track)]
    }
}

/// Preview and export both render through this class, so they show the same picture.
final class FrameCompositor: NSObject, AVVideoCompositing, @unchecked Sendable {
    let sourcePixelBufferAttributes:[String:any Sendable]?=[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange,
                                                          kCVPixelBufferMetalCompatibilityKey as String:true]
    let requiredPixelBufferAttributesForRenderContext:[String:any Sendable]=[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,
                                                                           kCVPixelBufferMetalCompatibilityKey as String:true]
    private let queue=DispatchQueue(label:"aquaintel.video.render",qos:.userInitiated)
    private let lock=NSLock()
    private var generation=0
    private static let context=CIContext(options:[.cacheIntermediates:false])
    // Video tagged BT.709 decodes with Apple's gamma, not the one in CGColorSpace.itur_709.
    // Taking the space from the same tags keeps untouched footage unchanged.
    static let output=CVImageBufferCreateColorSpaceFromAttachments([
        kCVImageBufferColorPrimariesKey:kCVImageBufferColorPrimaries_ITU_R_709_2,
        kCVImageBufferTransferFunctionKey:kCVImageBufferTransferFunction_ITU_R_709_2,
        kCVImageBufferYCbCrMatrixKey:kCVImageBufferYCbCrMatrix_ITU_R_709_2] as CFDictionary)!.takeRetainedValue()

    private func current()->Int {lock.withLock {generation}}
    func renderContextChanged(_ newRenderContext:AVVideoCompositionRenderContext) {}
    func cancelAllPendingVideoCompositionRequests() {lock.withLock {generation+=1}}
    func startRequest(_ request:AVAsynchronousVideoCompositionRequest) {
        let ticket=current()
        queue.async {
            guard ticket==self.current() else {request.finishCancelledRequest();return}
            autoreleasepool {
                guard let step=request.videoCompositionInstruction as? FrameInstruction,
                      let target=request.renderContext.newPixelBuffer() else {
                    request.finish(with:VideoError("Không dựng được khung hình."));return
                }
                let bounds=CGRect(origin:.zero,size:request.renderContext.size)
                var image=CIImage(color:.black).cropped(to:bounds)
                if let source=request.sourceFrame(byTrackID:step.track) {
                    image=Self.place(step.origin.picture(source),step,bounds).composited(over:image)
                }
                if let overlay=step.overlay {image=overlay.composited(over:image)}
                CVBufferSetAttachment(target,kCVImageBufferColorPrimariesKey,kCVImageBufferColorPrimaries_ITU_R_709_2,.shouldPropagate)
                CVBufferSetAttachment(target,kCVImageBufferTransferFunctionKey,kCVImageBufferTransferFunction_ITU_R_709_2,.shouldPropagate)
                CVBufferSetAttachment(target,kCVImageBufferYCbCrMatrixKey,kCVImageBufferYCbCrMatrix_ITU_R_709_2,.shouldPropagate)
                Self.context.render(image,to:target,bounds:bounds,colorSpace:Self.output)
                request.finish(withComposedVideoFrame:target)
            }
        }
    }

    static func place(_ source:CIImage,_ step:FrameInstruction,_ bounds:CGRect)->CIImage {
        // preferredTransform uses a top-left origin, Core Image a bottom-left one.
        let flip=CGAffineTransform(a:1,b:0,c:0,d:-1,tx:0,ty:source.extent.height)
        var image=source.transformed(by:flip.concatenating(step.transform).concatenating(CGAffineTransform(scaleX:1,y:-1)))
        image=image.transformed(by:CGAffineTransform(translationX:-image.extent.minX,y:-image.extent.minY))
        let graded=step.grade.vignette(fit(step.grade.apply(image),step.blur,bounds),bounds)
        guard step.compare else {return graded}
        let half=CGRect(x:bounds.minX,y:bounds.minY,width:bounds.width/2,height:bounds.height)
        let line=CIImage(color:.white).cropped(to:CGRect(x:half.maxX-2,y:bounds.minY,width:4,height:bounds.height))
        return line.composited(over:fit(image,step.blur,bounds).cropped(to:half).composited(over:graded))
    }

    static func fit(_ image:CIImage,_ blur:Bool,_ bounds:CGRect)->CIImage {
        func scaled(_ factor:CGFloat)->CIImage {
            let size=image.extent.size
            return image.transformed(by:CGAffineTransform(scaleX:factor,y:factor).concatenating(
                CGAffineTransform(translationX:bounds.midX-size.width*factor/2,y:bounds.midY-size.height*factor/2)))
        }
        let ratios=[bounds.width/image.extent.width,bounds.height/image.extent.height]
        let fill=scaled(ratios.max()!)
        guard blur else {return fill.cropped(to:bounds)}
        let backdrop=fill.clampedToExtent().applyingGaussianBlur(sigma:bounds.width/27)
            .applyingFilter("CIColorControls",parameters:[kCIInputBrightnessKey:-0.12]).cropped(to:bounds)
        return scaled(ratios.min()!).composited(over:backdrop).cropped(to:bounds)
    }
}

enum CaptionArt {
    /// The shop mark, copied into the app by macos/build.sh.
    static let mark=Bundle.main.url(forResource:"watermark",withExtension:"png").flatMap {NSImage(contentsOf:$0)}

    static func draw(_ caption:VideoProject.Caption,watermark:Bool,canvas:CGSize)->CIImage? {
        let mark=watermark ? Self.mark : nil
        let logo=caption.logo.isEmpty ? nil : NSImage(contentsOfFile:caption.logo)
        let texts=[caption.name,caption.size,caption.price,caption.contact].map {$0.trimmingCharacters(in:.whitespacesAndNewlines)}
        guard logo != nil || mark != nil || texts.contains(where:{!$0.isEmpty}) else {return nil}
        guard let ctx=CGContext(data:nil,width:Int(canvas.width),height:Int(canvas.height),bitsPerComponent:8,bytesPerRow:0,
                                space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue) else {return nil}
        NSGraphicsContext.saveGraphicsState()
        defer {NSGraphicsContext.restoreGraphicsState()}
        NSGraphicsContext.current=NSGraphicsContext(cgContext:ctx,flipped:false)
        // Vertical apps cover the bottom and right edge with their own buttons.
        let tall=canvas.height>canvas.width
        let safe=NSEdgeInsets(top:tall ? 220 : 60,left:60,bottom:tall ? 400 : 60,right:tall ? 150 : 60)
        let atTop=caption.position=="top"

        let navy=NSColor(srgbRed:0.06,green:0.18,blue:0.25,alpha:1)
        let teal=NSColor(srgbRed:0,green:0.49,blue:0.45,alpha:1)
        let yellow=NSColor(srgbRed:1,green:0.84,blue:0.22,alpha:1)
        let card=caption.style=="card", badge=caption.style=="badge"
        let ink=card ? navy : NSColor.white
        let specs:[(String,CGFloat,NSFont.Weight,NSColor)]=[
            (texts[0],64,.heavy,ink),
            (texts[1],38,.medium,card ? navy.withAlphaComponent(0.72) : .white),
            (texts[2],badge ? 76 : 70,.heavy,card ? teal : badge ? navy : yellow),
            (texts[3],36,.semibold,ink)]
        let pad:CGFloat=caption.style=="plain" ? 0 : 36
        let limit=min(canvas.width-safe.left-safe.right,900)-pad*2
        struct Line {let text:NSAttributedString;let size:CGSize;let pill:Bool}
        var lines=[Line]()
        for (index,(text,size,weight,color)) in specs.enumerated() where !text.isEmpty {
            var attributes:[NSAttributedString.Key:Any]=[.font:NSFont.systemFont(ofSize:size,weight:weight),.foregroundColor:color]
            if caption.style=="plain" {
                let shadow=NSShadow()
                shadow.shadowColor=NSColor.black.withAlphaComponent(0.75)
                shadow.shadowBlurRadius=12
                shadow.shadowOffset=NSSize(width:0,height:-3)
                attributes[.shadow]=shadow
            }
            let string=NSAttributedString(string:text,attributes:attributes)
            let pill=badge && index==2
            let box=string.boundingRect(with:CGSize(width:limit-(pill ? 48 : 0),height:2000),options:[.usesLineFragmentOrigin,.usesFontLeading])
            lines.append(Line(text:string,size:CGSize(width:ceil(box.width)+2,height:ceil(box.height)),pill:pill))
        }
        if !lines.isEmpty {
            let gap:CGFloat=12
            let height=lines.reduce(0) {$0+$1.size.height+($1.pill ? 20 : 0)}+gap*CGFloat(lines.count-1)+pad*2
            let width=lines.map {$0.size.width+($0.pill ? 48 : 0)}.max()!+pad*2
            let box=CGRect(x:safe.left,y:atTop ? canvas.height-safe.top-height : safe.bottom,width:width,height:height)
            if card || badge {
                (card ? NSColor.white.withAlphaComponent(0.94) : navy.withAlphaComponent(0.88)).setFill()
                NSBezierPath(roundedRect:box,xRadius:32,yRadius:32).fill()
            }
            var y=box.maxY-pad
            for line in lines {
                let extra:CGFloat=line.pill ? 10 : 0
                y-=line.size.height+extra*2
                if line.pill {
                    yellow.setFill()
                    NSBezierPath(roundedRect:CGRect(x:box.minX+pad,y:y,width:line.size.width+48,height:line.size.height+extra*2),xRadius:20,yRadius:20).fill()
                }
                line.text.draw(with:CGRect(origin:CGPoint(x:box.minX+pad+(line.pill ? 24 : 0),y:y+extra),size:line.size),options:[.usesLineFragmentOrigin,.usesFontLeading])
                y-=gap
            }
        }
        if let logo, logo.size.width>0, logo.size.height>0 {
            let factor=min(200/logo.size.width,140/logo.size.height)
            let size=CGSize(width:logo.size.width*factor,height:logo.size.height*factor)
            logo.draw(in:CGRect(x:safe.left,y:atTop ? safe.bottom : canvas.height-safe.top-size.height,width:size.width,height:size.height))
        }
        // Same row as the logo, on the other side, so it never meets the caption.
        if let mark {
            let size=CGSize(width:400,height:400*mark.size.height/mark.size.width)
            let right=atTop ? safe.right : 60
            // The shadow keeps white readable on pale sand.
            ctx.setShadow(offset:CGSize(width:0,height:-2),blur:10,color:CGColor(gray:0,alpha:0.6))
            mark.draw(in:CGRect(x:canvas.width-right-size.width,y:atTop ? safe.bottom : canvas.height-safe.top-size.height,width:size.width,height:size.height),
                      from:.zero,operation:.sourceOver,fraction:0.8)
        }
        return ctx.makeImage().map {CIImage(cgImage:$0)}
    }
}

/// Everything read from one clip's file. Kept apart from VideoTimeline.init on purpose: with all of it in
/// one function, Swift 6.4 -O reserved too little memory for it and the app could crash (tests/async_frames.py).
@MainActor private struct Footage {
    let asset:AVURLAsset   // a track does not keep its file open by itself
    let video:AVAssetTrack
    let cut:CMTimeRange
    let transform:CGAffineTransform
    let origin:FootageColor
    let balance:WaterBalance
    let voice:(AVAssetTrack,CMTimeRange)?

    init(_ clip:VideoProject.Clip) async throws {
        let url=URL(fileURLWithPath:clip.path),name=url.lastPathComponent
        guard FileManager.default.isReadableFile(atPath:clip.path) else {throw VideoError("Không tìm thấy \(name). Chọn lại file gốc.")}
        let asset=AVURLAsset(url:url,options:[AVURLAssetPreferPreciseDurationAndTimingKey:true])
        guard let source=try await asset.loadTracks(withMediaType:.video).first else {throw VideoError("\(name) không có hình.")}
        let (available,transform)=try await source.load(.timeRange,.preferredTransform)
        let wanted=CMTimeRange(start:CMTime(seconds:clip.start,preferredTimescale:600),end:CMTime(seconds:clip.end,preferredTimescale:600))
        let cut=wanted.intersection(available)
        guard cut.duration.seconds>0.03 else {throw VideoError("Đoạn cắt của \(name) nằm ngoài video.")}
        self.asset=asset;video=source;self.cut=cut;self.transform=transform
        origin=try await FootageColor(source)
        balance=await WaterBalance.measure(asset,available)
        voice=clip.muted ? nil : try await Self.voice(asset,cut)
    }

    private static func voice(_ asset:AVURLAsset,_ cut:CMTimeRange) async throws -> (AVAssetTrack,CMTimeRange)? {
        guard let track=try await asset.loadTracks(withMediaType:.audio).first else {return nil}
        let part=cut.intersection(try await track.load(.timeRange))
        return part.duration.seconds>0 ? (track,part) : nil
    }
}

/// The cut itself. Colours, captions and volume can change without rebuilding it.
@MainActor
final class VideoTimeline {
    struct Span {let range:CMTimeRange;let transform:CGAffineTransform;let balance:WaterBalance;let origin:FootageColor}
    private var grades=[VideoProject.Look:[WaterBalance:Grade]]()
    let composition=AVMutableComposition()
    private(set) var spans=[Span]()
    private var picture:AVMutableCompositionTrack!
    private var sound:AVMutableCompositionTrack?
    private var music:AVMutableCompositionTrack?
    let key:String

    static func key(_ project:VideoProject)->String {
        project.clips.map {"\($0.path)|\($0.start)|\($0.end)|\($0.speed)|\($0.muted)"}.joined(separator:"\n")+"\n♪"+project.music.path
    }

    init(_ project:VideoProject) async throws {
        key=Self.key(project)
        guard !project.clips.isEmpty else {throw VideoError("Thêm ít nhất một clip.")}
        guard let track=composition.addMutableTrack(withMediaType:.video,preferredTrackID:kCMPersistentTrackID_Invalid) else {
            throw VideoError("Không tạo được dòng thời gian.")
        }
        picture=track
        var cursor=CMTime.zero
        for clip in project.clips {
            let read=try await Footage(clip),cut=read.cut
            defer {withExtendedLifetime(read.asset) {}}
            try picture.insertTimeRange(cut,of:read.video,at:cursor)
            for swap in read.origin.relabel {picture.replaceFormatDescription(swap.0,with:swap.1)}
            if let (voice,part)=read.voice {
                if sound==nil {sound=composition.addMutableTrack(withMediaType:.audio,preferredTrackID:kCMPersistentTrackID_Invalid)}
                try sound?.insertTimeRange(part,of:voice,at:cursor+(part.start-cut.start))
            }
            let length=CMTime(seconds:cut.duration.seconds/clip.speed,preferredTimescale:600)
            if clip.speed != 1 {composition.scaleTimeRange(CMTimeRange(start:cursor,duration:cut.duration),toDuration:length)}
            let end=clip.speed==1 ? cursor+cut.duration : cursor+length
            spans.append(Span(range:CMTimeRange(start:cursor,end:end),transform:read.transform,balance:read.balance,origin:read.origin))
            cursor=end
        }
        if !project.music.path.isEmpty {
            let (file,source,range)=try await Self.song(project.music.path)
            defer {withExtendedLifetime(file) {}}
            music=composition.addMutableTrack(withMediaType:.audio,preferredTrackID:kCMPersistentTrackID_Invalid)
            var at=CMTime.zero
            while at<cursor {
                let piece=CMTimeRange(start:range.start,duration:min(range.duration,cursor-at))
                try music?.insertTimeRange(piece,of:source,at:at)
                at=at+piece.duration
            }
        }
    }

    private static func song(_ path:String) async throws -> (AVURLAsset,AVAssetTrack,CMTimeRange) {
        let url=URL(fileURLWithPath:path)
        guard FileManager.default.isReadableFile(atPath:path) else {throw VideoError("Không tìm thấy nhạc \(url.lastPathComponent). Chọn lại file.")}
        let asset=AVURLAsset(url:url,options:[AVURLAssetPreferPreciseDurationAndTimingKey:true])
        guard let source=try await asset.loadTracks(withMediaType:.audio).first else {throw VideoError("\(url.lastPathComponent) không có âm thanh.")}
        let range=try await source.load(.timeRange)
        guard range.duration.seconds>0.1 else {throw VideoError("File nhạc quá ngắn.")}
        return (asset,source,range)
    }

    var duration:CMTime {spans.last!.range.end}

    private func grade(_ look:VideoProject.Look,_ balance:WaterBalance)->Grade {
        if let hit=grades[look]?[balance] {return hit}
        if grades.count>24 {grades.removeAll()}
        let made=Grade(look,balance)
        grades[look,default:[:]][balance]=made
        return made
    }

    /// compare shows the untouched footage on the left half. Exports never use it.
    func pictures(_ project:VideoProject,compare:Bool=false)->AVVideoComposition {
        let overlay=CaptionArt.draw(project.caption,watermark:project.watermark,canvas:project.canvas)
        let result=AVMutableVideoComposition()
        result.customVideoCompositorClass=FrameCompositor.self
        result.renderSize=project.canvas
        result.frameDuration=CMTime(value:1,timescale:30)
        result.colorPrimaries=AVVideoColorPrimaries_ITU_R_709_2
        result.colorTransferFunction=AVVideoTransferFunction_ITU_R_709_2
        result.colorYCbCrMatrix=AVVideoYCbCrMatrix_ITU_R_709_2
        result.instructions=zip(spans,project.clips).map {span,clip in
            FrameInstruction(range:span.range,track:picture.trackID,transform:span.transform,grade:grade(clip.look,span.balance),
                             blur:project.fit=="blur",compare:compare,origin:span.origin,overlay:overlay)
        }
        return result
    }

    func audio(_ project:VideoProject)->AVAudioMix {
        let mix=AVMutableAudioMix()
        if let sound {
            let input=AVMutableAudioMixInputParameters(track:sound)
            input.audioTimePitchAlgorithm = .spectral
            input.setVolume(Float(project.volume),at:.zero)
            mix.inputParameters.append(input)
        }
        if let music {
            let input=AVMutableAudioMixInputParameters(track:music)
            let volume=Float(project.music.volume)
            let fade=CMTime(seconds:min(1.5,duration.seconds/3),preferredTimescale:600)
            input.setVolume(volume,at:.zero)
            input.setVolumeRamp(fromStartVolume:volume,toEndVolume:0,timeRange:CMTimeRange(start:duration-fade,duration:fade))
            mix.inputParameters.append(input)
        }
        return mix
    }

    func item(_ project:VideoProject,compare:Bool=false)->AVPlayerItem {
        let item=AVPlayerItem(asset:composition)
        item.audioTimePitchAlgorithm = .spectral
        item.videoComposition=pictures(project,compare:compare)
        item.audioMix=audio(project)
        return item
    }

    /// Writes beside the destination, then swaps in the finished file.
    func export(_ project:VideoProject,to target:URL,progress:@escaping @MainActor (Double)->Void) async throws {
        let used=(project.clips.map(\.path)+[project.music.path,project.caption.logo]).filter {!$0.isEmpty}
        let real={(path:String) in URL(fileURLWithPath:path).resolvingSymlinksInPath().path}
        guard !used.map(real).contains(real(target.path)) else {throw VideoError("Không thể ghi đè file gốc. Chọn tên khác.")}
        guard let session=AVAssetExportSession(asset:composition,presetName:AVAssetExportPresetHighestQuality) else {throw VideoError("Máy không hỗ trợ xuất video này.")}
        session.videoComposition=pictures(project)
        session.audioMix=audio(project)
        session.audioTimePitchAlgorithm = .spectral
        session.shouldOptimizeForNetworkUse=true
        let files=FileManager.default
        let folder=try files.url(for:.itemReplacementDirectory,in:.userDomainMask,appropriateFor:target,create:true)
        defer {try? files.removeItem(at:folder)}
        let draft=folder.appendingPathComponent("video.mp4")
        let watch=Task {
            for await state in session.states(updateInterval:0.25) {
                if case .exporting(let value)=state {progress(value.fractionCompleted)}
            }
        }
        defer {watch.cancel()}
        try await session.export(to:draft,as:.mp4)
        try Task.checkCancellation()
        if files.fileExists(atPath:target.path) {_ = try files.replaceItemAt(target,withItemAt:draft)}
        else {try files.moveItem(at:draft,to:target)}
    }
}
