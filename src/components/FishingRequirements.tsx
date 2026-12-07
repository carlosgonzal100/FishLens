import { FRESH_RULES, MARINE_RULES, LICENSE_SOURCE, REGION_1_RULES, hasNoDecLimit, licenseInfo, regulationsFor } from "../fish/regulations";
import type { FishCard } from "../fish/fishDatabase";

export function LicenseRequirements({water}: {water: FishCard["water"]}) {
  const info = licenseInfo[water];
  return <section><h2>{info.title} — license requirements</h2><p>{info.text}</p><p><a href={LICENSE_SOURCE} target="_blank" rel="noreferrer">Official NYSDEC license and registration requirements</a></p></section>;
}
export function CatchRegulations({fish}: {fish: FishCard}) {
  const rules = regulationsFor(fish.slug);
  return <section><h2>Catch Regulations &amp; Limits</h2>
    {rules.length ? rules.map((rule,i)=><div key={i} style={{marginBottom:12}}><p><strong>{rule.area}</strong></p><p>Season: {rule.season}</p><p>Size: {rule.size}</p><p>Limit: {rule.limit}</p></div>) : hasNoDecLimit(fish.slug) ? <p>NYSDEC's saltwater regulations do not list a specific season, size, or limit for this species. Other rules may still apply.</p> : <p>Species-specific limits have not been added. This does not mean fishing or harvest is unrestricted.</p>}
    <p>2026 reference information. Special waterbody, gear, measurement and other rules may apply. Check current official rules before fishing.</p>
    <p><a href={fish.water === "freshwater" ? FRESH_RULES : MARINE_RULES} target="_blank" rel="noreferrer">Official NYSDEC fishing regulations</a></p>
    {fish.water === "freshwater" && <p><a href={REGION_1_RULES} target="_blank" rel="noreferrer">NYSDEC Long Island (Region 1) special freshwater rules</a></p>}
  </section>;
}
