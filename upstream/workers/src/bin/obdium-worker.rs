// Replay worker derived from GPL-3.0 obdium modules; no serial or GUI dependency.
#[path = "../obdium_scalar.rs"] mod scalar;
#[path = "../obdium_response.rs"] mod response;
#[path = "../obdium_cmd.rs"] mod cmd;
use cmd::Command;
use response::Response;
use scalar::{Scalar, Unit, UnitPreferences};
use serde_json::{json, Value};
use std::io::{self,Read};
mod obd {
    use super::*;
    #[derive(Debug)] pub enum Error { InvalidResponse, NoData }
    pub struct OBD { pub frames: std::collections::HashMap<String,String>, pub unit_preferences:UnitPreferences }
    impl OBD {
        fn query(&self,command:Command)->Response {
            let pid=String::from_utf8_lossy(&command.get_pid()).to_string();
            self.frames.get(&pid).and_then(|raw|self.parse_pid_response(raw).ok()).unwrap_or(Response::no_data())
        }
    }
    include!("../obdium_methods.rs");
}
use obd::OBD;
fn main()->Result<(),Box<dyn std::error::Error>> {
    let mut raw=String::new();io::stdin().take(65537).read_to_string(&mut raw)?;
    let data:Value=serde_json::from_str(&raw)?;
    let frames:std::collections::HashMap<String,String>=serde_json::from_value(data["frames"].clone())?;
    let mut obd=OBD{frames,unit_preferences:UnitPreferences::default()};
    let values=[("010C",obd.rpm()),("0104",obd.engine_load()),("0105",obd.coolant_temp())];
    let result=json!({"readings":values.iter().map(|(pid,s)|json!({"pid":pid,"value":if s.unit==Unit::NoData {None}else{Some(s.value)},"unit":s.unit.as_str()})).collect::<Vec<_>>()});
    println!("{result}");Ok(())
}
