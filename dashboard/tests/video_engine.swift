// Renders generated footage through the real engine. Run with tests/video_engine.sh.
import AVFoundation
import AppKit
import CoreImage

@main @MainActor struct EngineTest {
    static var failed=0
    static func check(_ ok:Bool,_ label:String) {print(ok ? "ok   \(label)" : "FAIL \(label)");if !ok {failed+=1}}

    /// Blue field with a red block in the stored top-left quarter, plus a tone.
    static func footage(_ url:URL,rotated:Bool=false,hdr:Bool=false,seconds:Double=2) async throws {
        let w=640,h=360
        try? FileManager.default.removeItem(at:url)
        let writer=try AVAssetWriter(outputURL:url,fileType:.mov)
        var settings:[String:Any]=[AVVideoCodecKey:hdr ? AVVideoCodecType.hevc : .h264,AVVideoWidthKey:w,AVVideoHeightKey:h]
        settings[AVVideoColorPropertiesKey]=hdr ? [AVVideoColorPrimariesKey:AVVideoColorPrimaries_ITU_R_2020,AVVideoTransferFunctionKey:AVVideoTransferFunction_ITU_R_2100_HLG,AVVideoYCbCrMatrixKey:AVVideoYCbCrMatrix_ITU_R_2020]
            : [AVVideoColorPrimariesKey:AVVideoColorPrimaries_ITU_R_709_2,AVVideoTransferFunctionKey:AVVideoTransferFunction_ITU_R_709_2,AVVideoYCbCrMatrixKey:AVVideoYCbCrMatrix_ITU_R_709_2]
        if hdr {settings[AVVideoCompressionPropertiesKey]=[AVVideoProfileLevelKey:"HEVC_Main10_AutoLevel"]}
        let video=AVAssetWriterInput(mediaType:.video,outputSettings:settings)
        if rotated {video.transform=CGAffineTransform(a:0,b:1,c:-1,d:0,tx:CGFloat(h),ty:0)}
        let format=hdr ? kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange : kCVPixelFormatType_32BGRA
        let adaptor=AVAssetWriterInputPixelBufferAdaptor(assetWriterInput:video,sourcePixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:format,kCVPixelBufferWidthKey as String:w,kCVPixelBufferHeightKey as String:h,kCVPixelBufferIOSurfacePropertiesKey as String:[String:Any]()])
        let audio=AVAssetWriterInput(mediaType:.audio,outputSettings:[AVFormatIDKey:kAudioFormatMPEG4AAC,AVSampleRateKey:44100,AVNumberOfChannelsKey:1])
        writer.add(video);writer.add(audio)
        guard writer.startWriting() else {throw writer.error!}
        writer.startSession(atSourceTime:.zero)
        // The writer holds video back until it has matching sound.
        while !audio.isReadyForMoreMediaData {try await Task.sleep(nanoseconds:2_000_000)}
        audio.append(try tone(seconds))
        audio.markAsFinished()
        let space=CGColorSpace(name:hdr ? CGColorSpace.itur_2100_HLG : CGColorSpace.itur_709)!
        let full=CGRect(x:0,y:0,width:w,height:h)
        let picture=CIImage(color:CIColor(red:0.8,green:0.1,blue:0.1,colorSpace:space)!).cropped(to:CGRect(x:0,y:h/2,width:w/2,height:h/2))
            .composited(over:CIImage(color:CIColor(red:0.1,green:0.3,blue:0.8,colorSpace:space)!).cropped(to:full))
        let context=CIContext()
        for frame in 0..<Int(seconds*30) {
            while !video.isReadyForMoreMediaData {try await Task.sleep(nanoseconds:2_000_000)}
            var buffer:CVPixelBuffer?
            CVPixelBufferPoolCreatePixelBuffer(nil,adaptor.pixelBufferPool!,&buffer)
            context.render(picture,to:buffer!,bounds:full,colorSpace:space)
            adaptor.append(buffer!,withPresentationTime:CMTime(value:CMTimeValue(frame),timescale:30))
        }
        video.markAsFinished()
        await writer.finishWriting()
        if let error=writer.error {throw error}
    }
    static func pcm(_ seconds:Double)->AVAudioPCMBuffer {
        let format=AVAudioFormat(commonFormat:.pcmFormatFloat32,sampleRate:44100,channels:1,interleaved:true)!
        let count=AVAudioFrameCount(seconds*44100)
        let buffer=AVAudioPCMBuffer(pcmFormat:format,frameCapacity:count)!
        buffer.frameLength=count
        for i in 0..<Int(count) {buffer.floatChannelData![0][i]=0.4*sin(Float(i)*2 * .pi*440/44100)}
        return buffer
    }
    static func tone(_ seconds:Double) throws -> CMSampleBuffer {
        let buffer=pcm(seconds)
        var sample:CMSampleBuffer?
        var timing=CMSampleTimingInfo(duration:CMTime(value:1,timescale:44100),presentationTimeStamp:.zero,decodeTimeStamp:.invalid)
        CMSampleBufferCreate(allocator:nil,dataBuffer:nil,dataReady:false,makeDataReadyCallback:nil,refcon:nil,formatDescription:buffer.format.formatDescription,sampleCount:CMItemCount(buffer.frameLength),sampleTimingEntryCount:1,sampleTimingArray:&timing,sampleSizeEntryCount:0,sampleSizeArray:nil,sampleBufferOut:&sample)
        CMSampleBufferSetDataBufferFromAudioBufferList(sample!,blockBufferAllocator:nil,blockBufferMemoryAllocator:nil,flags:0,bufferList:buffer.audioBufferList)
        return sample!
    }

    struct Shot {
        let rep:NSBitmapImageRep
        func at(_ x:Double,_ y:Double)->[Int] {
            let color=rep.colorAt(x:Int(x*Double(rep.pixelsWide-1)),y:Int(y*Double(rep.pixelsHigh-1)))!
            return [color.redComponent,color.greenComponent,color.blueComponent].map {Int($0*255)}
        }
        func red(_ x:Double,_ y:Double)->Bool {let c=at(x,y);return c[0]>c[2]+40}
        func blue(_ x:Double,_ y:Double)->Bool {let c=at(x,y);return c[2]>c[0]+40}
    }
    static func shot(_ url:URL,_ time:Double,save:String?=nil) async throws -> Shot {
        let maker=AVAssetImageGenerator(asset:AVURLAsset(url:url))
        maker.requestedTimeToleranceBefore = .zero;maker.requestedTimeToleranceAfter = .zero
        let rep=NSBitmapImageRep(cgImage:try await maker.image(at:CMTime(seconds:time,preferredTimescale:600)).image)
        if let save {try rep.representation(using:.png,properties:[:])!.write(to:url.deletingLastPathComponent().appendingPathComponent(save))}
        return Shot(rep:rep)
    }
    static func loudness(_ url:URL,from:Double,to:Double) async throws -> Double {
        let asset=AVURLAsset(url:url)
        guard let track=try await asset.loadTracks(withMediaType:.audio).first else {return 0}
        let reader=try AVAssetReader(asset:asset)
        let output=AVAssetReaderTrackOutput(track:track,outputSettings:[AVFormatIDKey:kAudioFormatLinearPCM,AVLinearPCMBitDepthKey:16,AVLinearPCMIsFloatKey:false,AVLinearPCMIsBigEndianKey:false,AVLinearPCMIsNonInterleaved:false])
        reader.timeRange=CMTimeRange(start:CMTime(seconds:from,preferredTimescale:600),end:CMTime(seconds:to,preferredTimescale:600))
        reader.add(output);reader.startReading()
        var sum=0.0,count=0.0
        while let sample=output.copyNextSampleBuffer() {
            guard let block=CMSampleBufferGetDataBuffer(sample) else {continue}
            var data=[Int16](repeating:0,count:CMBlockBufferGetDataLength(block)/2)
            CMBlockBufferCopyDataBytes(block,atOffset:0,dataLength:data.count*2,destination:&data)
            for value in data {let v=Double(value)/32768;sum+=v*v};count+=Double(data.count)
        }
        return count>0 ? (sum/count).squareRoot() : 0
    }

    static func main() async throws {
        let dir=URL(fileURLWithPath:CommandLine.arguments[1])
        DispatchQueue.global().asyncAfter(deadline:.now()+60) {print("FAIL timed out");exit(1)}
        let file={(name:String) in dir.appendingPathComponent(name)}
        async let a:Void=footage(file("wide.mov"))
        async let b:Void=footage(file("tall.mov"),rotated:true)
        async let c:Void=footage(file("hdr.mov"),hdr:true)
        _ = try await (a,b,c)
        do {
            let music=try AVAudioFile(forWriting:file("music.m4a"),settings:[AVFormatIDKey:kAudioFormatMPEG4AAC,AVSampleRateKey:44100,AVNumberOfChannelsKey:1],commonFormat:.pcmFormatFloat32,interleaved:true)
            try music.write(from:pcm(0.8))
        }
        let logo=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:100,pixelsHigh:100,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
        for x in 0..<100 {for y in 0..<100 {logo.setColor(NSColor(deviceRed:0,green:1,blue:0,alpha:1),atX:x,y:y)}}
        try logo.representation(using:.png,properties:[:])!.write(to:file("logo.png"))

        func clip(_ name:String,_ start:Double=0,_ end:Double=2,_ speed:Double=1,_ muted:Bool=false)->VideoProject.Clip {.init(path:file(name).path,start:start,end:end,speed:speed,muted:muted)}
        func render(_ project:VideoProject,_ name:String) async throws -> URL {
            try await VideoTimeline(project).export(project,to:file(name)) {_ in}
            return file(name)
        }
        func info(_ url:URL) async throws -> (CGSize,Double,String) {
            let asset=AVURLAsset(url:url),track=try await asset.loadTracks(withMediaType:.video)[0]
            let formats=try await track.load(.formatDescriptions)
            let code=CMFormatDescriptionGetMediaSubType(formats[0])
            return (try await track.load(.naturalSize),try await asset.load(.duration).seconds,String(bytes:[24,16,8,0].map {UInt8(code>>$0 & 255)},encoding:.ascii)!)
        }

        // Joined clips: 1s wide, 1s at half speed = 2s, 1s at double speed = 0.5s.
        var project=VideoProject()
        project.clips=[clip("wide.mov",0.5,1.5),clip("tall.mov",0,1,0.5,true),clip("hdr.mov",0,1,2)]
        let joined=try await render(project,"joined.mp4")
        let (size,duration,codec)=try await info(joined)
        check(size==CGSize(width:1080,height:1920),"9:16 is \(size)")
        check(abs(duration-3.5)<0.05,"trim and speed duration \(duration)")
        check(codec=="avc1","codec \(codec)")
        let wide=try await shot(joined,0.5)
        check(wide.red(0.2,0.25)&&wide.blue(0.8,0.25)&&wide.blue(0.2,0.75),"landscape orientation \(wide.at(0.2,0.25)) \(wide.at(0.8,0.75))")
        let original=try await shot(file("wide.mov"),1).at(0.8,0.75)
        check(zip(wide.at(0.8,0.75),original).allSatisfy {abs($0-$1)<6},"colour survives export \(original) \(wide.at(0.8,0.75))")
        let tall=try await shot(joined,2)
        check(tall.red(0.8,0.25)&&tall.blue(0.2,0.25)&&tall.blue(0.8,0.75),"iPhone portrait orientation \(tall.at(0.8,0.25)) \(tall.at(0.2,0.25))")
        let hdr=try await shot(joined,3.2)
        check(hdr.red(0.2,0.25)&&hdr.blue(0.8,0.75),"HDR tone-mapped \(hdr.at(0.2,0.25)) \(hdr.at(0.8,0.75))")
        let voice=try await loudness(joined,from:0.2,to:0.8),silent=try await loudness(joined,from:1.3,to:2.7)
        check(voice>0.05&&silent<0.01,"mute applies per clip \(voice) \(silent)")

        // Blurred frame, captions, logo, looped music with the clip sound off.
        project.clips=[clip("wide.mov")]
        project.fit="blur";project.volume=0
        project.caption = .init(name:"Hồng mi bóng đêm Fila",size:"Size 4–5 cm",price:"120.000đ / con",contact:"Zalo 0900 000 000",style:"card",position:"bottom",logo:file("logo.png").path)
        project.music = .init(path:file("music.m4a").path,volume:0.8)
        for style in ["card","plain","badge"] {
            project.caption.style=style
            if style=="badge" {project.caption.position="top";project.ratio="1:1"}
            let url=try await render(project,style+".mp4")
            let image=try await shot(url,1,save:style+".png")
            if style=="card" {
                check(image.at(0.08,0.75).allSatisfy {$0>200},"white caption card \(image.at(0.08,0.75))")
                let green=image.at(0.1,0.15)
                check(green[1]>200&&green[0]<120,"logo top-left \(green)")
                check(image.red(0.2,0.45)&&image.blue(0.8,0.55),"whole picture kept on blur")
            }
            if style=="badge" {check(try await info(url).0==CGSize(width:1080,height:1080),"1:1 size")}
        }
        let begin=try await loudness(file("card.mp4"),from:0.1,to:0.4),late=try await loudness(file("card.mp4"),from:1,to:1.3),tail=try await loudness(file("card.mp4"),from:1.9,to:2)
        check(begin>0.1&&late>0.05&&tail<begin/3,"music loops then fades \(begin) \(late) \(tail)")

        // The shop mark sits opposite the caption, on the right, and only when switched on.
        for (ratio,position) in [("9:16","bottom"),("9:16","top"),("1:1","bottom"),("16:9","top")] {
            var marked=VideoProject();marked.ratio=ratio;marked.clips=[clip("wide.mov",0,0.3)];marked.caption = .init(name:"Fila",position:position)
            let without=try await shot(render(marked,"mark.mp4"),0.1).rep
            marked.watermark=true
            let name="mark-"+ratio.replacingOccurrences(of:":",with:"x")+"-"+position
            let with=try await shot(render(marked,name+".mp4"),0.1,save:name+".png").rep
            var box=CGRect.null
            for x in stride(from:0,to:with.pixelsWide,by:4) {for y in stride(from:0,to:with.pixelsHigh,by:4) {
                let a=with.colorAt(x:x,y:y)!,b=without.colorAt(x:x,y:y)!
                if abs(a.greenComponent-b.greenComponent)>0.3 {box=box.union(CGRect(x:x,y:y,width:1,height:1))}
            }}
            let middle=CGFloat(with.pixelsHigh)/2
            // The logo can reach x=260 on the left of the same row.
            check(box.midX>CGFloat(with.pixelsWide)/2&&box.minX>300&&(position=="top" ? box.minY>middle : box.maxY<middle),"watermark \(ratio) caption \(position) at \(box)")
        }

        // Colour controls move in the direction their labels promise.
        project=VideoProject();project.ratio="16:9";project.clips=[clip("wide.mov",0,0.3)]
        func tint(_ x:Double=0.8,_ y:Double=0.75,_ change:(inout VideoProject.Look)->Void) async throws -> [Int] {
            var next=project;change(&next.clips[0].look)
            return try await shot(render(next,"look.mp4"),0.1).at(x,y)
        }
        func spread(_ c:[Int])->Int {c.max()!-c.min()!}
        let plain=try await tint {_ in},warm=try await tint {$0.warmth=1},light=try await tint {$0.light=0.6},grey=try await tint {$0.vivid = -1}
        let black=try await tint {$0.water = -1},deep=try await tint {$0.water=1},off=try await tint {$0.water = -1;$0.mix=0}
        let red=try await tint(0.2,0.25) {_ in},fish=try await tint(0.2,0.25) {$0.fish=1},kept=try await tint(0.2,0.25) {$0.water = -1}
        check(warm[0]-warm[2]>plain[0]-plain[2]+5,"warmth is warmer \(warm)")
        check(light.reduce(0,+)>plain.reduce(0,+)+20,"light brightens \(light)")
        check(spread(grey)<12,"vivid -1 is grey \(grey)")
        check(spread(black)<spread(plain)/3&&black.max()!<plain.max()!,"water -1 turns blue to black \(black)")
        check(spread(kept)>spread(red)-12,"while the red fish keeps its colour \(red) \(kept)")
        check(deep.reduce(0,+)<plain.reduce(0,+)-20&&deep[2]>deep[0]+60,"water +1 deepens blue \(deep)")
        check(spread(fish)>=spread(red)&&fish[0]>fish[2],"fish keeps red saturated \(fish)")
        check(zip(off,plain).allSatisfy {abs($0-$1)<4},"mix 0 is the original \(off)")

        // A pale scene under blue light comes back to near neutral.
        let tinted=(0..<4000).map {i->SIMD3<Double> in let v=0.05+0.6*Double(i%100)/100;return SIMD3(v*0.55,v*0.75,v+0.04)}
        let balance=WaterBalance(tinted),fixed=balance.apply(SIMD3(0.275,0.375,0.54),1)
        check(fixed.min()/fixed.max()>0.68&&0.275/0.54<0.52,"auto balance removes a blue cast \(fixed)")
        check(WaterBalance([])==WaterBalance(),"auto balance is safe without pixels")

        // Thumbnails and measurement must see the same HDR mapping as the preview.
        var bright=project;bright.clips=[clip("hdr.mov")]
        let seen=try await VideoTimeline(bright),viewer=AVAssetImageGenerator(asset:seen.composition),moment=CMTime(value:1,timescale:1)
        viewer.videoComposition=seen.pictures(bright)
        let shown=Shot(rep:NSBitmapImageRep(cgImage:try await viewer.image(at:moment).image)).at(0.8,0.75)
        let still=Shot(rep:NSBitmapImageRep(cgImage:try await stillMaker(AVURLAsset(url:file("hdr.mov")),640).image(at:moment).image)).at(0.8,0.75)
        check(zip(shown,still).allSatisfy {abs($0-$1)<8},"HDR thumbnail matches preview \(shown) \(still)")

        // Same picture on every path, whatever the order of SDR and HDR clips.
        func frame(_ project:VideoProject,_ time:Double,_ path:String) async throws -> [Int] {
            let at=CMTime(seconds:time,preferredTimescale:600),line=try await VideoTimeline(project)
            if path=="export" {
                let url=file("path.mp4");try await line.export(project,to:url) {_ in}
                return try await shot(url,time).at(0.8,0.75)
            }
            if path=="still" {
                let maker=AVAssetImageGenerator(asset:line.composition);maker.videoComposition=line.pictures(project)
                maker.requestedTimeToleranceBefore = .zero;maker.requestedTimeToleranceAfter = .zero
                return Shot(rep:NSBitmapImageRep(cgImage:try await maker.image(at:at).image)).at(0.8,0.75)
            }
            let item=path=="original" ? AVPlayerItem(url:file("wide.mov")) : line.item(project),output=AVPlayerItemVideoOutput(outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,
                AVVideoColorPropertiesKey:[AVVideoColorPrimariesKey:AVVideoColorPrimaries_ITU_R_709_2,AVVideoTransferFunctionKey:AVVideoTransferFunction_ITU_R_709_2,AVVideoYCbCrMatrixKey:AVVideoYCbCrMatrix_ITU_R_709_2]])
            let player=AVPlayer(playerItem:item)
            while item.status == .unknown {try await Task.sleep(nanoseconds:10_000_000)}
            await player.seek(to:at,toleranceBefore:.zero,toleranceAfter:.zero)
            item.add(output)
            for _ in 0..<100 {
                if let buffer=output.copyPixelBuffer(forItemTime:at,itemTimeForDisplay:nil) {
                    // Read the bytes back in the space the compositor wrote them.
                    let image=CIImage(cvPixelBuffer:buffer,options:[.colorSpace:FrameCompositor.output])
                    return Shot(rep:NSBitmapImageRep(cgImage:CIContext().createCGImage(image,from:image.extent)!)).at(0.8,0.75)
                }
                try await Task.sleep(nanoseconds:20_000_000)
            }
            return [0,0,0]
        }
        // Reading a player's pixels back brightens midtones a little, even for a file played as is.
        // Measure that offset on the original footage and expect exactly the same for edited clips.
        var bare=project;bare.clips=[clip("wide.mov",0,0.5)]
        let original2=try await frame(bare,0.2,"original"),edited=try await frame(bare,0.2,"player"),flatStill=try await frame(bare,0.2,"still")
        check(zip(original2,edited).allSatisfy {abs($0-$1)<5},"untouched clip plays like the original file \(original2) \(edited)")
        let offset=zip(original2,flatStill).map {$0-$1}
        for names in [["wide.mov","hdr.mov"],["hdr.mov","wide.mov"]] {
            var mix=project;mix.clips=names.map {clip($0,0,0.5)}
            for (index,time) in [0.2,0.8].enumerated() {
                let a=try await frame(mix,time,"still"),b=try await frame(mix,time,"export"),c=try await frame(mix,time,"player")
                check(zip(a,b).allSatisfy {abs($0-$1)<8}&&zip(zip(a,c),offset).allSatisfy {abs($0.1-$0.0-$1)<8},"\(names[index]) in \(names[0]) first: still \(a) export \(b) player \(c)")
            }
        }

        // Colour belongs to each clip, and comparison is only in the preview.
        var pair=project;pair.clips=[clip("wide.mov",0,0.5),clip("wide.mov",0,0.5)];pair.clips[1].look.vivid = -1
        let both=try await render(pair,"pair.mp4")
        let one=try await shot(both,0.2).at(0.8,0.75),two=try await shot(both,0.8).at(0.8,0.75)
        check(spread(one)>100&&spread(two)<12,"each clip has its own colour \(one) \(two)")
        pair.clips=[pair.clips[1]]
        let line=try await VideoTimeline(pair),maker=AVAssetImageGenerator(asset:line.composition)
        maker.videoComposition=line.pictures(pair,compare:true)
        let split=Shot(rep:NSBitmapImageRep(cgImage:try await maker.image(at:CMTime(seconds:0.2,preferredTimescale:600)).image))
        check(spread(split.at(0.3,0.75))>100&&spread(split.at(0.8,0.75))<12,"comparison shows original on the left")

        // Never write over footage, and leave nothing behind after a cancel.
        do {try await VideoTimeline(project).export(project,to:file("wide.mov")) {_ in};check(false,"source is protected")}
        catch {check(true,"source is protected")}
        project.clips=[clip("gone.mov")]
        do {_ = try await VideoTimeline(project);check(false,"missing file is reported")}
        catch {check(error.localizedDescription.contains("gone.mov"),"missing file is reported")}
        project.clips=Array(repeating:clip("wide.mov"),count:12)
        let long=try await VideoTimeline(project),copy=project
        let job=Task {try await long.export(copy,to:file("cancel.mp4")) {_ in}}
        try await Task.sleep(nanoseconds:300_000_000)
        job.cancel()
        let result=await job.result
        if case .success=result {check(false,"cancel stops export")} else {check(true,"cancel stops export")}
        check(!FileManager.default.fileExists(atPath:file("cancel.mp4").path),"cancel leaves no file")
        exit(failed==0 ? 0 : 1)
    }
}
