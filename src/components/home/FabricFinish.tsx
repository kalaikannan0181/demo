import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router";
import { AutoVideo } from "../AutoVideo";

const handloomSpecs = [
  { label: "Warp & Weft", value: "Pure 3-ply twisted mulberry silk" },
  { label: "Zari Work", value: "Hand-beaten silver thread dipped in 24k gold wash" },
  { label: "Loom Hours", value: "180–240 hours across three-shuttle korvai throws" },
  { label: "Provenance", value: "Kanchipuram & Varanasi master weaver clusters" },
];

export function FabricFinish() {
  return (
    <section className="fabric-finish">
      <div className="fabric-heading">
        <p className="eyebrow">HANDLOOM STUDY / 08</p>
        <h2>Warp &amp; drape.</h2>
        <p>
          Inside our working pit looms—witness the rhythm of hand-thrown shuttles, real gold zari
          weft, and how six yards of pure mulberry silk catches natural light in motion.
        </p>
      </div>

      <div className="handloom-showcase">
        <div className="handloom-video-frame">
          <AutoVideo src="/videos/handloom.mp4" />
          <span className="handloom-video-badge">08 · HANDLOOM WEAVE IN MOTION</span>
        </div>

        <div className="handloom-panel">
          <p className="eyebrow">THREE-SHUTTLE KORVAI CRAFT</p>
          <h3>Born on the pit loom, finished for heirloom movement.</h3>
          <p className="handloom-copy">
            Every VAEL saree begins as undyed mulberry filaments tensioned across teakwood beams.
            Master weavers interlock body and border temples by hand so the pallu drapes with
            architectural weight yet flows effortlessly with every step.
          </p>

          <dl className="handloom-specs">
            {handloomSpecs.map((spec) => (
              <div key={spec.label} className="handloom-spec-row">
                <dt>{spec.label}</dt>
                <dd>{spec.value}</dd>
              </div>
            ))}
          </dl>

          <div className="handloom-actions">
            <Link className="button dark" to="/shop">
              Discover the saree edit <ArrowUpRight />
            </Link>
            <Link className="button ghost" to="/product/kanjeevaram-crimson-bridal">
              Inspect bridal weave
            </Link>
          </div>
        </div>
      </div>

      <div className="fabric-footer">
        <p>WARP · WEFT · ZARI · DRAPE</p>
        <span>CERTIFIED SILK MARK HANDLOOM</span>
      </div>
    </section>
  );
}
