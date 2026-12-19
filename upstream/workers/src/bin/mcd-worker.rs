#[path = "../mcd_scalar.rs"] mod scalar;
#[path = "../mcd_codec.rs"] mod codec;
mod model { pub use mcd_schema::*; }
use serde_json::{json, Value};
use std::io::{self, Read};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut raw=String::new();io::stdin().take(65537).read_to_string(&mut raw)?;
    let data:Value=serde_json::from_str(&raw)?;
    let structure: mcd_schema::Structure=serde_json::from_value(data["structure"].clone())?;
    let bytes: Vec<u8>=serde_json::from_value(data["bytes"].clone())?;
    let rows=codec::decode_structure_into(&structure,&bytes);
    let result=json!({"rows":rows.iter().map(|r|json!({"name":r.name,"path":r.path,"unit":r.unit,"value":r.value.display(),"decode_error":matches!(r.value,codec::DecodedValue::Error(_))})).collect::<Vec<_>>()});
    println!("{result}");Ok(())
}
