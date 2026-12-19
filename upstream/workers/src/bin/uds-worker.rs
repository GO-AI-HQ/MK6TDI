// PolyForm Noncommercial 1.0.0. Personal offline use only; see notices.
extern crate alloc;
#[path = "../uds_dtc.rs"] mod dtc;
use serde_json::{json, Value};
use std::io::{self,Read};
fn main()->Result<(),Box<dyn std::error::Error>> {
    let mut raw=String::new();io::stdin().take(65537).read_to_string(&mut raw)?;
    let data:Value=serde_json::from_str(&raw)?;
    let bytes:Vec<u8>=serde_json::from_value(data["bytes"].clone())?;
    if bytes.is_empty()||bytes.len()>512 {return Err("Invalid record".into());}
    let answer=dtc::DtcExtendedData{record:bytes[0],data:bytes[1..].to_vec()};
    let rows=dtc::split_records(&answer,dtc::standard_length);
    let result=json!({"records":rows.iter().map(|r|json!({"record":r.number,"bytes":r.data,"extent":format!("{:?}",r.extent)})).collect::<Vec<_>>(),"controller_layout_verified":false});
    println!("{result}");Ok(())
}
