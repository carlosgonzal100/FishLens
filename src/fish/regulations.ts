// Curated NYSDEC 2026 reference data, not a location-specific compliance engine.
export const FRESH_RULES = "https://dec.ny.gov/sites/default/files/2026-03/fishguide26.pdf";
export const MARINE_RULES = "https://dec.ny.gov/things-to-do/saltwater-fishing/recreational-fishing-regulations";
export const LICENSE_SOURCE = "https://dec.ny.gov/regulatory/permits-licenses/sporting-and-use";
export type Rule = { area: string; season: string; size: string; limit: string };
const bass: Rule[] = [{area:"Statewide freshwater, unless special rules apply",season:"June 15–November 30",size:"12 inches minimum",limit:"5 black bass combined daily"},{area:"Statewide freshwater, unless special rules apply",season:"December 1–June 14",size:"Catch and release; artificial lures only",limit:"No harvest"}];
const fresh = (season:string,size:string,limit:string): Rule[] => [{area:"Statewide freshwater, unless special rules apply",season,size,limit}];
const marine = (season:string,size:string,limit:string): Rule[] => [{area:"New York marine waters",season,size,limit}];
const rules: Record<string, Rule[]> = {
  "largemouth-bass":bass,"smallmouth-bass":bass,
  "chain-pickerel":fresh("May 1–March 15","15 inches minimum","5 daily"),
  "walleye":fresh("May 1–March 15","15 inches minimum","5 daily"),
  "yellow-perch":fresh("Year-round","No statewide minimum","50 daily"),
  "bluegill":fresh("Year-round","No statewide minimum","25 sunfish combined daily"),
  "pumpkinseed":fresh("Year-round","No statewide minimum","25 sunfish combined daily"),
  "winter-flounder":marine("April 1–May 30","12 inches minimum","2 possession limit"),
  "weakfish":marine("Year-round","16 inches minimum (whole fish)","1 possession limit"),
  "oyster-toadfish":marine("July 16–May 14","10 inches minimum","3 possession limit"),
  "atlantic-cod":marine("September 1–May 31","23 inches minimum","5 possession limit"),
  "spanish-mackerel":marine("Year-round","14 inches minimum","15 possession limit"),
  "fluke":[...marine("May 4–August 1","19 inches minimum","3 possession limit"),...marine("August 2–October 15","19.5 inches minimum","3 possession limit")],
  "black-sea-bass":[...marine("May 16–August 31","16 inches minimum","3 possession limit"),...marine("September 1–December 31","16 inches minimum","6 possession limit")],
  "striped-bass":[{area:"Marine waters south of George Washington Bridge",season:"April 15–December 15",size:"28–31 inch slot (consult official measurement rules)",limit:"1 possession limit"},{area:"Hudson River north of George Washington Bridge",season:"April 1–November 30",size:"23–28 inch slot (consult official measurement rules)",limit:"1 possession limit"}],

  // More marine species from the NYSDEC saltwater limits table (last changed May 12, 2026).
  "porgy":[{area:"New York marine waters (scup)",season:"May 1–December 31",size:"9.5 inches minimum from shore; 11 inches minimum from a boat",limit:"30 possession limit (party and charter boats have different limits by season)"}],
  "blackfish":[
    {area:"Long Island Sound (tautog)",season:"April 1–April 30",size:"16 inches minimum",limit:"2 possession limit"},
    {area:"Long Island Sound (tautog)",season:"October 11–December 9",size:"16 inches minimum",limit:"3 possession limit"},
    {area:"NY Bight, outside Long Island Sound (tautog)",season:"April 1–April 30",size:"16 inches minimum",limit:"2 possession limit"},
    {area:"NY Bight, outside Long Island Sound (tautog)",season:"October 15–December 22",size:"16 inches minimum",limit:"4 possession limit"},
  ],
  "bluefish":marine("Year-round","No minimum size","5 possession limit (7 on licensed party and charter boats)"),
  "american-eel":[...marine("Year-round","9 inches minimum","25 possession limit (50 on licensed party and charter boats)"),...fresh("Year-round","9 inches minimum","25 daily")],
  "hickory-shad":[...marine("Year-round","No minimum size","5 possession limit"),...fresh("August 1–November 30","Any size","5 daily")],
  "atlantic-menhaden":marine("Year-round","No minimum size","100 possession limit"),
  "cobia":marine("Year-round","43 inches minimum","1 per angler (no more than 2 per boat)"),
  "king-mackerel":marine("Year-round","23 inches minimum","3 possession limit"),
  "red-drum":marine("Year-round","No minimum size; fish over 27 inches may not be kept","No limit for fish under 27 inches"),
  "haddock":marine("Year-round","18 inches minimum","No possession limit"),
  "pollock":marine("Year-round","19 inches minimum","No possession limit"),
  "monkfish":marine("Year-round","17 inches minimum (or 11-inch tail)","No possession limit"),
  "yellowtail-flounder":marine("Year-round","13 inches minimum","No possession limit"),
  "smooth-dogfish":marine("No season listed by NYSDEC","No minimum size","Any number"),
  "spiny-dogfish":marine("No season listed by NYSDEC","No minimum size","Any number"),

  // Species that may not be kept on Long Island.
  "atlantic-sturgeon":[{area:"All New York waters",season:"Closed: no possession allowed (moratorium)",size:"None may be kept",limit:"0 — in fresh water, even catch and release fishing for sturgeon is prohibited"}],
  "american-shad":[{area:"New York marine waters",season:"Closed: no possession allowed",size:"None may be kept",limit:"0"},{area:"Hudson River and tributaries",season:"Closed: possession prohibited",size:"None may be kept",limit:"0"}],
  "alewife":[{area:"Marine waters south of George Washington Bridge, including Long Island (river herring)",season:"Closed: no possession allowed",size:"None may be kept",limit:"0"},{area:"Hudson River north of George Washington Bridge",season:"March 15–June 15",size:"No minimum size",limit:"10 per angler or 50 per boat"}],
  "blueback-herring":[{area:"Marine waters south of George Washington Bridge, including Long Island (river herring)",season:"Closed: no possession allowed",size:"None may be kept",limit:"0"},{area:"Hudson River north of George Washington Bridge",season:"March 15–June 15",size:"No minimum size",limit:"10 per angler or 50 per boat"}],

  // Statewide trout rules (effective April 1, 2026). Long Island has many special trout waters.
  "brook-trout":[{area:"Lakes and ponds, statewide",season:"April 1–October 15",size:"No minimum size",limit:"5 daily"},{area:"Inland trout streams, statewide",season:"April 1–October 15 (October 16–March 31: catch and release, artificial lures only)",size:"No minimum size",limit:"5 daily, no more than 2 longer than 12 inches"},{area:"Long Island (Region 1)",season:"Catch and release only in many Long Island waters",size:"See the NYSDEC Region 1 rules",limit:"See the NYSDEC Region 1 rules"}],
  "brown-trout":[{area:"Lakes and ponds, statewide",season:"Year-round",size:"No minimum size",limit:"5 daily, no more than 2 longer than 12 inches"},{area:"Inland trout streams, statewide",season:"April 1–October 15 (October 16–March 31: catch and release, artificial lures only)",size:"No minimum size",limit:"5 daily, no more than 2 longer than 12 inches"},{area:"Long Island (Region 1)",season:"Special rules on many waters",size:"See the NYSDEC Region 1 rules",limit:"See the NYSDEC Region 1 rules"}],
  "rainbow-trout":[{area:"Lakes and ponds, statewide",season:"Year-round",size:"No minimum size",limit:"5 daily, no more than 2 longer than 12 inches"},{area:"Inland trout streams, statewide",season:"April 1–October 15 (October 16–March 31: catch and release, artificial lures only)",size:"No minimum size",limit:"5 daily, no more than 2 longer than 12 inches"},{area:"Long Island (Region 1)",season:"Special rules on many waters",size:"See the NYSDEC Region 1 rules",limit:"See the NYSDEC Region 1 rules"}],
  "common-carp":fresh("Year-round (covered by DEC's \"all other species\" rule)","Any size","Any number"),
};
// Species NYSDEC's saltwater limits table does not list (checked December 2026).
const NO_DEC_LIMIT = new Set(["atlantic-mackerel","kingfish","sea-robin"]);
export const REGION_1_RULES = "https://dec.ny.gov/things-to-do/freshwater-fishing/regulations/region-1-special-fishing";
export function hasNoDecLimit(slug:string): boolean { return NO_DEC_LIMIT.has(slug); }
export function regulationsFor(slug:string): Rule[] { return Object.prototype.hasOwnProperty.call(rules,slug) ? rules[slug] : []; }
export const licenseInfo = {
 freshwater:{title:"Freshwater fishing",text:"Anglers aged 16 or older generally need a New York freshwater fishing license. Annual, seven-day and one-day licenses are available. Exemptions include anglers under 16 and certain licensed preserves."},
 saltwater:{title:"Saltwater fishing",text:"Anglers aged 16 or older generally need free recreational marine fishing registration when fishing for marine fish or migratory marine fish in applicable waters. Exceptions and additional permits may apply, including federal permits for certain species."},
};
