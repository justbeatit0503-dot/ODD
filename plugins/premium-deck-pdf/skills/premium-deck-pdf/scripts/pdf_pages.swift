import PDFKit
import AppKit
let a=CommandLine.arguments
let d=PDFDocument(url:URL(fileURLWithPath:a[1]))!
let s=Double(a[3])!
for p in a[4].split(separator:",").map({Int($0)!}) {
 let pg=d.page(at:p-1)!; let b=pg.bounds(for:.mediaBox)
 let w=Int(b.width*s),h=Int(b.height*s)
 let r=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:w,pixelsHigh:h,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
 NSGraphicsContext.saveGraphicsState(); let c=NSGraphicsContext(bitmapImageRep:r)!; NSGraphicsContext.current=c
 NSColor.white.set(); NSRect(x:0,y:0,width:w,height:h).fill(); c.cgContext.scaleBy(x:s,y:s); pg.draw(with:.mediaBox,to:c.cgContext); NSGraphicsContext.restoreGraphicsState()
 try! r.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:"\(a[2])\(p).png"))
}
print(d.pageCount)
