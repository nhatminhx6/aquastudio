import AVKit
import UniformTypeIdentifiers
import WebKit

/// Native half of the #video tab. aquaintel/video.js calls it through the "video" message handler.
@MainActor
final class VideoEditor: NSObject, WKScriptMessageHandlerWithReply {
    private weak var web:WKWebView?
    private weak var window:NSWindow?
    private let host:String
    private let screen=AVPlayerView()
    private let player=AVPlayer()
    private var timeline:VideoTimeline?
    private var request=0
    private var exporting:Task<Void,Never>?
    private var finished:URL?
    var busy:Bool {exporting != nil}

    private var rate:NSKeyValueObservation?

    init(web:WKWebView,window:NSWindow,host:String) {
        self.web=web
        self.window=window
        self.host=host
        super.init()
        screen.player=player
        // The system controls dim the whole picture, which makes colour impossible to judge.
        screen.controlsStyle = .none
        screen.videoGravity = .resizeAspect
        screen.wantsLayer=true
        screen.layer?.cornerRadius=12
        screen.layer?.masksToBounds=true
        screen.isHidden=true
        web.addSubview(screen)
        player.actionAtItemEnd = .pause
        player.addPeriodicTimeObserver(forInterval:CMTime(value:1,timescale:15),queue:.main) {[weak self] _ in
            MainActor.assumeIsolated {self?.tick()}
        }
        // Reaching the end pauses the player without another periodic callback.
        rate=player.observe(\.rate) {[weak self] _,_ in
            DispatchQueue.main.async {self?.tick()}
        }
        web.configuration.userContentController.addScriptMessageHandler(self,contentWorld:.page,name:"video")
    }

    func userContentController(_ controller:WKUserContentController,didReceive message:WKScriptMessage,
                               replyHandler:@escaping @MainActor @Sendable (Any?,String?)->Void) {
        guard message.frameInfo.isMainFrame, message.frameInfo.securityOrigin.host==host,
              let body=message.body as? [String:Any],let action=body["action"] as? String else {
            replyHandler(nil,"Yêu cầu video không hợp lệ.");return
        }
        Task {
            do {replyHandler(try await handle(action,body),nil)}
            catch {replyHandler(nil,error.localizedDescription)}
        }
    }

    private func handle(_ action:String,_ body:[String:Any]) async throws -> Any {
        switch action {
        case "pick": return try await pick(body["kind"] as? String ?? "video",many:body["many"] as? Bool ?? false)
        case "probe":
            var found=[[String:Any]]()
            for path in body["paths"] as? [String] ?? [] {found.append(await Self.probe(path))}
            return found
        case "frame":
            let value={(key:String) in (body[key] as? NSNumber)?.doubleValue ?? 0}
            screen.frame=CGRect(x:value("x"),y:value("y"),width:value("width"),height:value("height"))
            screen.isHidden = !(body["visible"] as? Bool ?? false) || player.currentItem==nil
            if screen.isHidden {player.pause()}
        case "load": return try await load(try project(body),seek:(body["seek"] as? NSNumber)?.doubleValue,compare:body["compare"] as? Bool ?? false)
        case "looks": return try await looks(body)
        case "clear":
            request+=1
            player.replaceCurrentItem(with:nil)
            timeline=nil
            screen.isHidden=true
        case "play":
            guard let timeline else {return false}
            if player.rate != 0 {player.pause()}
            else {
                if player.currentTime().seconds>=timeline.duration.seconds-0.05 {await player.seek(to:.zero,toleranceBefore:.zero,toleranceAfter:.zero)}
                player.play()
            }
            tick()
        case "seek":
            player.pause()
            await player.seek(to:CMTime(seconds:(body["time"] as? NSNumber)?.doubleValue ?? 0,preferredTimescale:600),toleranceBefore:.zero,toleranceAfter:.zero)
            tick()
        case "position": return player.currentTime().seconds.isFinite ? player.currentTime().seconds : 0
        case "export": return try await export(try project(body),name:body["name"] as? String ?? "Video cá")
        case "cancel": exporting?.cancel()
        case "reveal": if let finished {NSWorkspace.shared.activateFileViewerSelecting([finished])}
        default: throw VideoError("Yêu cầu video không hợp lệ.")
        }
        return true
    }

    private func project(_ body:[String:Any]) throws -> VideoProject {
        guard let raw=body["project"] as? [String:Any] else {throw VideoError("Thiếu dự án video.")}
        return try JSONDecoder().decode(VideoProject.self,from:JSONSerialization.data(withJSONObject:raw))
    }

    private func load(_ project:VideoProject,seek:Double?,compare:Bool) async throws -> Any {
        request+=1
        let turn=request
        let before=player.currentTime()
        if let timeline,timeline.key==VideoTimeline.key(project),let item=player.currentItem {
            item.videoComposition=timeline.pictures(project,compare:compare)
            item.audioMix=timeline.audio(project)
            if player.rate==0 || seek != nil {
                await player.seek(to:seek.map {CMTime(seconds:$0,preferredTimescale:600)} ?? before,toleranceBefore:.zero,toleranceAfter:.zero)
            }
            return ["duration":timeline.duration.seconds]
        }
        let next=try await VideoTimeline(project)
        // A newer edit arrived while this one was loading.
        guard turn==request else {return ["stale":true]}
        player.pause()
        timeline=next
        player.replaceCurrentItem(with:next.item(project,compare:compare))
        let wanted=seek.map {CMTime(seconds:$0,preferredTimescale:600)} ?? before
        await player.seek(to:min(max(wanted.isValid ? wanted : .zero,.zero),next.duration),toleranceBefore:.zero,toleranceAfter:.zero)
        return ["duration":next.duration.seconds]
    }

    /// One frame of the clip through every preset, so the choice is made on the real fish.
    private func looks(_ body:[String:Any]) async throws -> Any {
        guard let path=body["path"] as? String,let raw=body["looks"] as? [[String:Any]],raw.count<=12 else {throw VideoError("Yêu cầu video không hợp lệ.")}
        let list=try JSONDecoder().decode([VideoProject.Look].self,from:JSONSerialization.data(withJSONObject:raw))
        let asset=AVURLAsset(url:URL(fileURLWithPath:path),options:[AVURLAssetPreferPreciseDurationAndTimingKey:true])
        guard let track=try await asset.loadTracks(withMediaType:.video).first else {throw VideoError("Không đọc được clip.")}
        let balance=await WaterBalance.measure(asset,try await track.load(.timeRange))
        let maker=try await stillMaker(asset,360)
        let image=CIImage(cgImage:try await maker.image(at:CMTime(seconds:(body["time"] as? NSNumber)?.doubleValue ?? 0,preferredTimescale:600)).image)
        let context=CIContext()
        return list.map {look->String in
            let grade=Grade(look,balance)
            let shown=grade.vignette(grade.apply(image),image.extent)
            guard let made=context.createCGImage(shown,from:image.extent),
                  let data=NSBitmapImageRep(cgImage:made).representation(using:.jpeg,properties:[.compressionFactor:0.8]) else {return ""}
            return "data:image/jpeg;base64,"+data.base64EncodedString()
        }
    }

    private func pick(_ kind:String,many:Bool) async throws -> Any {
        guard let window else {return []}
        let panel=NSOpenPanel()
        panel.allowsMultipleSelection=many
        panel.allowedContentTypes=kind=="audio" ? [.audio] : kind=="image" ? [.png,.jpeg,.heic,.webP] : [.movie]
        panel.message=kind=="audio" ? "Chọn nhạc nền" : kind=="image" ? "Chọn logo" : "Chọn video cá"
        guard await panel.beginSheetModal(for:window) == .OK else {return []}
        var found=[[String:Any]]()
        for url in panel.urls {
            found.append(kind=="video" ? await Self.probe(url.path) : ["path":url.path,"name":url.lastPathComponent])
        }
        return found
    }

    static func probe(_ path:String) async -> [String:Any] {
        let url=URL(fileURLWithPath:path)
        var info:[String:Any]=["path":path,"name":url.lastPathComponent]
        guard FileManager.default.isReadableFile(atPath:path) else {info["missing"]=true;return info}
        let asset=AVURLAsset(url:url,options:[AVURLAssetPreferPreciseDurationAndTimingKey:true])
        do {
            guard let track=try await asset.loadTracks(withMediaType:.video).first else {throw VideoError("Không có hình.")}
            let range=try await track.load(.timeRange)
            info["begin"]=max(0,range.start.seconds)
            info["duration"]=range.end.seconds
            let maker=AVAssetImageGenerator(asset:asset)
            maker.appliesPreferredTrackTransform=true
            maker.maximumSize=CGSize(width:160,height:160)
            maker.requestedTimeToleranceBefore = .positiveInfinity
            maker.requestedTimeToleranceAfter = .positiveInfinity
            let image=try await maker.image(at:CMTime(seconds:range.start.seconds+range.duration.seconds/3,preferredTimescale:600)).image
            if let data=NSBitmapImageRep(cgImage:image).representation(using:.jpeg,properties:[.compressionFactor:0.7]) {
                info["thumb"]="data:image/jpeg;base64,"+data.base64EncodedString()
            }
        } catch {
            if info["duration"]==nil {info["broken"]=true}
        }
        return info
    }

    private func export(_ project:VideoProject,name:String) async throws -> Any {
        guard !busy else {throw VideoError("Đang xuất một video khác.")}
        guard let window else {return false}
        let next=try await VideoTimeline(project)
        let panel=NSSavePanel()
        panel.allowedContentTypes=[.mpeg4Movie]
        panel.canCreateDirectories=true
        panel.nameFieldStringValue=name.replacingOccurrences(of:"/",with:"-").replacingOccurrences(of:":",with:"-")+".mp4"
        guard await panel.beginSheetModal(for:window) == .OK,let target=panel.url else {return false}
        guard !busy else {throw VideoError("Đang xuất một video khác.")}
        start(next,project,target)
        return true
    }

    func start(_ timeline:VideoTimeline,_ project:VideoProject,_ target:URL) {
        player.pause()
        exporting=Task {
            let awake=ProcessInfo.processInfo.beginActivity(options:[.userInitiated,.idleSystemSleepDisabled],reason:"Xuất video")
            defer {ProcessInfo.processInfo.endActivity(awake);exporting=nil}
            do {
                try await timeline.export(project,to:target) {self.send(["type":"progress","value":$0])}
                finished=target
                send(["type":"done","name":target.lastPathComponent])
            } catch {
                if Task.isCancelled {send(["type":"cancelled"])}
                else {send(["type":"failed","message":error.localizedDescription])}
            }
        }
    }

    private func tick() {
        let time=player.currentTime().seconds
        if player.currentItem != nil,time.isFinite {send(["type":"time","value":time,"playing":player.rate != 0])}
    }

    private func send(_ event:[String:Any]) {
        web?.callAsyncJavaScript("window.videoEvent?.(event)",arguments:["event":event],in:nil,in:.page)
    }
}
