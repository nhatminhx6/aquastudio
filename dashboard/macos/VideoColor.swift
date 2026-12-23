import AVFoundation
import AppKit
import CoreImage

extension VideoProject {
    /// Every value is 0 when it does nothing. mix fades the whole grade.
    struct Look: Codable, Hashable {
        var auto=0.0, light=0.0, contrast=0.0, highlights=0.0, shadows=0.0, warmth=0.0
        var vivid=0.0, fish=0.0, water=0.0, plant=0.0
        var clarity=0.0, smooth=0.0, glow=0.0, vignette=0.0, mix=1.0
        var neutral:Bool {var copy=self;copy.mix=1;return mix==0 || copy==Look()}
    }
}

/// Stills through the real compositor, so measurement and preset thumbnails see the preview's picture.
@MainActor func stillMaker(_ asset:AVAsset,_ side:CGFloat) async throws -> AVAssetImageGenerator {
    guard let track=try await asset.loadTracks(withMediaType:.video).first else {throw VideoError("Không đọc được clip.")}
    let (size,transform,range)=try await track.load(.naturalSize,.preferredTransform,.timeRange)
    let shown=CGRect(origin:.zero,size:size).applying(transform)
    let carrier=AVMutableComposition()
    guard let lane=carrier.addMutableTrack(withMediaType:.video,preferredTrackID:kCMPersistentTrackID_Invalid) else {throw VideoError("Không đọc được clip.")}
    try lane.insertTimeRange(range,of:track,at:range.start)
    let origin=try await FootageColor(track)
    for swap in origin.relabel {lane.replaceFormatDescription(swap.0,with:swap.1)}
    let flat=AVMutableVideoComposition()
    flat.customVideoCompositorClass=FrameCompositor.self
    flat.renderSize=CGSize(width:abs(shown.width),height:abs(shown.height))
    flat.frameDuration=CMTime(value:1,timescale:30)
    flat.colorPrimaries=AVVideoColorPrimaries_ITU_R_709_2
    flat.colorTransferFunction=AVVideoTransferFunction_ITU_R_709_2
    flat.colorYCbCrMatrix=AVVideoYCbCrMatrix_ITU_R_709_2
    flat.instructions=[FrameInstruction(range:CMTimeRange(start:.zero,end:range.end),track:lane.trackID,transform:transform,
                                        grade:Grade(.init(),.init()),blur:false,compare:false,origin:origin,overlay:nil)]
    let maker=AVAssetImageGenerator(asset:carrier)
    maker.videoComposition=flat
    maker.maximumSize=CGSize(width:side,height:side)
    return maker
}

/// What one clip needs to look clean: measured once, constant for the clip so colour never flickers.
struct WaterBalance: Hashable {
    var veil=SIMD3<Double>(repeating:0)   // haze added by the water, linear light
    var gain=SIMD3<Double>(repeating:1)   // white balance and exposure
    var redFill=0.0                       // red rebuilt from green when the light has almost none

    @MainActor private static var known=[String:WaterBalance]()

    @MainActor static func measure(_ asset:AVURLAsset,_ range:CMTimeRange) async -> WaterBalance {
        let stamp=(try? asset.url.resourceValues(forKeys:[.contentModificationDateKey]))?.contentModificationDate?.timeIntervalSince1970 ?? 0
        let key="\(asset.url.path)|\(stamp)"
        if let hit=known[key] {return hit}
        guard let maker=try? await stillMaker(asset,128) else {return WaterBalance()}
        maker.requestedTimeToleranceBefore = .positiveInfinity
        maker.requestedTimeToleranceAfter = .positiveInfinity
        var pixels=[SIMD3<Double>]()
        for step in 0..<8 {
            let time=range.start+CMTimeMultiplyByFloat64(range.duration,multiplier:(Double(step)+0.5)/8)
            if let image=try? await maker.image(at:time).image {pixels+=sample(image)}
        }
        let result=WaterBalance(pixels)
        if !pixels.isEmpty {known[key]=result}
        return result
    }

    private static func sample(_ image:CGImage)->[SIMD3<Double>] {
        let w=image.width,h=image.height
        var data=[UInt8](repeating:0,count:w*h*4)
        guard let ctx=CGContext(data:&data,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,space:CGColorSpace(name:CGColorSpace.sRGB)!,
                                bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue) else {return []}
        ctx.draw(image,in:CGRect(x:0,y:0,width:w,height:h))
        return stride(from:0,to:data.count,by:4).map {i in
            SIMD3(Tone.linear(Double(data[i])/255),Tone.linear(Double(data[i+1])/255),Tone.linear(Double(data[i+2])/255))
        }
    }

    init() {}
    init(_ pixels:[SIMD3<Double>]) {
        guard pixels.count>500 else {return}
        func percentile(_ values:[Double],_ p:Double)->Double {let s=values.sorted();return s[Int(Double(s.count-1)*p)]}
        // Haze lifts the darkest pixels of each channel by a different amount.
        for c in 0..<3 {veil[c]=min(percentile(pixels.map {$0[c]},0.004),0.09)}
        let clear=pixels.map {p in SIMD3((0..<3).map {max(0,p[$0]-veil[$0])})}
        let average=clear.reduce(SIMD3<Double>(repeating:0),+)/Double(clear.count)
        if average.y>0 {redFill=min(max(0,1-average.x/average.y/0.45),1)}
        let filled=clear.map {fill($0,redFill)}
        // Pale things (sand, white scales, bubbles) show the colour of the light itself.
        let luma=filled.map(Tone.luma)
        let low=percentile(luma,0.72),high=percentile(luma,0.99)
        var white=SIMD3<Double>(repeating:0),weight=0.0
        for (p,y) in zip(filled,luma) where y>=low && y<=high && y>0.01 {
            let saturation=1-p.min()/max(p.max(),0.001)
            let w=pow(1-saturation,3)*y+0.0001
            white+=p*w;weight+=w
        }
        guard weight>0 else {return}
        white/=weight
        // Trust strong casts less, so a blue or red scene keeps its character.
        let cast=1-white.min()/max(white.max(),0.001)
        let trust=0.85-0.15*max(0,min(1,(cast-0.45)/0.5))
        // Aim for the slightly warm white of sand and scales in daylight, not a clinical grey.
        let grey=Tone.luma(white),target=SIMD3(1.00,1.01,0.88)
        for c in 0..<3 {gain[c]=min(max(pow(grey*target[c]/max(white[c],0.001),trust),0.6),1.7)}
        gain*=grey/max(Tone.luma(white*gain),0.001)
        let top=percentile(filled.map {Tone.luma($0*gain)},0.985)
        gain*=min(max(0.40/max(top,0.01),0.8),1.5)
    }

    private func fill(_ p:SIMD3<Double>,_ amount:Double)->SIMD3<Double> {
        SIMD3(p.x+amount*0.55*max(0,p.y-p.x),p.y,p.z)
    }
    func apply(_ p:SIMD3<Double>,_ amount:Double)->SIMD3<Double> {
        guard amount>0 else {return p}
        var q=p
        for c in 0..<3 {q[c]=max(0,q[c]-veil[c]*0.92*amount)}
        q=fill(q,redFill*amount)
        for c in 0..<3 {q[c]*=pow(gain[c],amount)}
        return q
    }
}

enum Tone {
    static func linear(_ v:Double)->Double {v<=0.04045 ? v/12.92 : pow((v+0.055)/1.055,2.4)}
    static func gamma(_ v:Double)->Double {v<=0.0031308 ? v*12.92 : 1.055*pow(v,1/2.4)-0.055}
    static func luma(_ p:SIMD3<Double>)->Double {0.2126*p.x+0.7152*p.y+0.0722*p.z}
    static func smooth(_ a:Double,_ b:Double,_ x:Double)->Double {let t=min(max((x-a)/(b-a),0),1);return t*t*(3-2*t)}
    /// OKLab keeps hue steady while brightness and saturation move.
    static func lab(_ p:SIMD3<Double>)->SIMD3<Double> {
        let l=cbrt(0.4122214708*p.x+0.5363325363*p.y+0.0514459929*p.z)
        let m=cbrt(0.2119034982*p.x+0.6806995451*p.y+0.1073969566*p.z)
        let s=cbrt(0.0883024619*p.x+0.2817188376*p.y+0.6299787005*p.z)
        return SIMD3(0.2104542553*l+0.7936177850*m-0.0040720468*s,1.9779984951*l-2.4285922050*m+0.4505937099*s,0.0259040371*l+0.7827717662*m-0.8086757660*s)
    }
    static func rgb(_ L:Double,_ C:Double,_ h:Double)->SIMD3<Double> {
        let a=C*cos(h),b=C*sin(h)
        let l=pow(L+0.3963377774*a+0.2158037573*b,3),m=pow(L-0.1055613458*a-0.0638541728*b,3),s=pow(L-0.0894841775*a-1.2914855480*b,3)
        return SIMD3(4.0767416621*l-3.3077115913*m+0.2309699292*s,-1.2684380046*l+2.6097574011*m-0.3413193965*s,-0.0041960863*l-0.7034186147*m+1.7076147010*s)
    }
    /// 1 at the centre hue, fading to 0 at the edge. Degrees.
    static func near(_ h:Double,_ centre:Double,_ width:Double)->Double {
        var d=abs(h-centre).truncatingRemainder(dividingBy:360);if d>180 {d=360-d}
        return 1-smooth(width*0.35,width,d)
    }
}

/// Point colour goes through one lookup table; sharpness, glow and vignette are applied around it.
final class Grade: @unchecked Sendable {
    let look:VideoProject.Look
    private let cube:Data
    private static let side=33
    private static let space=CGColorSpace(name:CGColorSpace.sRGB)!

    init(_ look:VideoProject.Look,_ balance:WaterBalance) {
        self.look=look
        guard !look.neutral else {cube=Data();return}
        let n=Self.side
        var table=[Float](repeating:1,count:n*n*n*4)
        table.withUnsafeMutableBufferPointer {buffer in
            let out=UncheckedBox(buffer)
            DispatchQueue.concurrentPerform(iterations:n) {b in
                for g in 0..<n {for r in 0..<n {
                    let source=SIMD3(Double(r),Double(g),Double(b))/Double(n-1)
                    let q=Self.colour(source,look,balance)
                    let i=((b*n+g)*n+r)*4
                    for c in 0..<3 {out.value[i+c]=Float(source[c]+(q[c]-source[c])*look.mix)}
                }}
            }
        }
        cube=table.withUnsafeBufferPointer {Data(buffer:$0)}
    }

    static func colour(_ source:SIMD3<Double>,_ k:VideoProject.Look,_ balance:WaterBalance)->SIMD3<Double> {
        var p=SIMD3(Tone.linear(source.x),Tone.linear(source.y),Tone.linear(source.z))
        p=balance.apply(p,k.auto)
        p*=pow(2,k.light)
        p*=SIMD3(1+0.22*k.warmth,1+0.02*k.warmth,1-0.26*k.warmth)
        // Roll highlights off instead of clipping white fish.
        let peak=p.max()
        if peak>0.75 {p*=(0.75+0.25*(1-exp(-(peak-0.75)/0.25)))/peak}
        let lab=Tone.lab(p)
        var L=lab.x,C=hypot(lab.y,lab.z),h=atan2(lab.z,lab.y)*180 / .pi
        if h<0 {h+=360}

        // Tone
        L+=k.shadows*0.16*(1-Tone.smooth(0.15,0.62,L))*Tone.smooth(0,0.2,L)
        L+=k.highlights*0.14*Tone.smooth(0.55,0.95,L)
        let pivot=0.56,power=max(0.5,1+0.75*k.contrast)
        L=min(max(L,0),1)
        L=L<pivot ? pivot*pow(L/pivot,power) : 1-(1-pivot)*pow((1-L)/(1-pivot),power)

        // Colour families. Sand and silver scales sit below the chroma gate and stay clean.
        let coloured=Tone.smooth(0.02,0.075,C)
        let warm=Tone.near(h,42,72)*Tone.smooth(0.028,0.085,C)
        let blue=Tone.near(h,268,62)*coloured
        let green=Tone.near(h,132,42)*coloured
        if k.vivid<0 {C*=1+k.vivid} else {C*=1+k.vivid*0.75*(1-0.75*min(C/0.24,1))*Tone.smooth(0.004,0.05,C)}
        // Violet light turns red and orange fish pink: bring pinks back towards red-orange.
        // Sand is too pale to count, and shadows are left alone so they do not turn brown.
        let body=Tone.smooth(0.040,0.075,C)
        let pink=h>300 ? h-360 : h
        if pink<38 {h=pink+(38-pink)*0.45*k.fish*Tone.near(h,14,44)*body*Tone.smooth(0.22,0.42,L)
            if h<0 {h+=360}
        }
        let dense=Tone.smooth(0.04,0.11,C)*(1-Tone.smooth(0.15,0.20,C))
        C*=1+k.fish*0.75*warm*(1+body*(1-Tone.smooth(0.09,0.19,C)))
        // Colour gets darker as it deepens, like dye rather than light. Fish that are already bright red stay bright.
        L-=k.fish*(0.035*Tone.smooth(0.4,0.8,L)+0.09*dense)*warm
        if k.water>0 {
            // Violet LED haze becomes deep, clean blue and drops behind the fish.
            h+=(246-h)*0.62*k.water*blue
            L*=1-0.34*k.water*blue
            C*=1+0.05*k.water*blue
        } else if k.water<0 {
            C*=1+0.9*k.water*blue
            L*=1+0.42*k.water*blue
        }
        h+=(138-h)*0.35*k.plant*green
        C*=1+0.45*k.plant*green

        L=min(max(L,0),1)
        let angle=h * .pi/180
        // Pull back only the chroma the screen cannot show, so reds keep their detail.
        var q=Tone.rgb(L,C,angle)
        if q.min()<(-0.0005) || q.max()>1.0005 {
            var low=0.0,high=1.0
            for _ in 0..<9 {
                let middle=(low+high)/2
                q=Tone.rgb(L,C*middle,angle)
                if q.min()<(-0.0005) || q.max()>1.0005 {high=middle} else {low=middle}
            }
            q=Tone.rgb(L,C*low,angle)
        }
        return SIMD3(Tone.gamma(min(max(q.x,0),1)),Tone.gamma(min(max(q.y,0),1)),Tone.gamma(min(max(q.z,0),1)))
    }

    func apply(_ source:CIImage)->CIImage {
        guard !look.neutral else {return source}
        let extent=source.extent,unit=min(extent.width,extent.height)/1080
        var image=source
        let smooth=look.smooth*look.mix,clarity=look.clarity*look.mix,glow=look.glow*look.mix
        if smooth>0 {
            image=image.clampedToExtent().applyingFilter("CINoiseReduction",parameters:["inputNoiseLevel":0.045*smooth,"inputSharpness":0.35])
        }
        image=image.applyingFilter("CIColorCubeWithColorSpace",parameters:["inputCubeDimension":Self.side,"inputCubeData":cube,"inputColorSpace":Self.space])
        if clarity>0 {
            image=image.clampedToExtent()
                .applyingFilter("CIUnsharpMask",parameters:[kCIInputRadiusKey:38*unit,kCIInputIntensityKey:0.38*clarity])
                .applyingFilter("CIUnsharpMask",parameters:[kCIInputRadiusKey:2.2*unit,kCIInputIntensityKey:0.55*clarity])
        }
        if glow>0 {
            image=image.clampedToExtent().applyingFilter("CIBloom",parameters:[kCIInputRadiusKey:26*unit,kCIInputIntensityKey:0.4*glow])
        }
        return image.cropped(to:extent)
    }

    func vignette(_ image:CIImage,_ bounds:CGRect)->CIImage {
        let amount=look.vignette*look.mix
        guard amount>0 else {return image}
        let far=hypot(bounds.width,bounds.height)/2
        let shade=CIFilter(name:"CIRadialGradient",parameters:[
            kCIInputCenterKey:CIVector(x:bounds.midX,y:bounds.midY),"inputRadius0":far*0.45,"inputRadius1":far*1.05,
            "inputColor0":CIColor(red:0,green:0,blue:0,alpha:0),"inputColor1":CIColor(red:0,green:0,blue:0,alpha:0.8*amount)])!.outputImage!
        return shade.cropped(to:bounds).composited(over:image)
    }
}

private struct UncheckedBox<T>: @unchecked Sendable {let value:T;init(_ value:T) {self.value=value}}
