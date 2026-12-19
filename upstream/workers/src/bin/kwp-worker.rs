// Hardware-free decoding only. The selected upstream modules have no transport.
#[path = "../kwp_blocks.rs"] mod blocks;
#[path = "../kwp_faults.rs"] mod faults;
use serde_json::{json, Value};
use std::io::{self, Read};
#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("{0}")] Value(String),
    #[error("{0}")] Unexpected(String),
    #[error(transparent)] Io(#[from] io::Error),
}
pub type Result<T> = std::result::Result<T, Error>;
pub mod kwp2000 { pub const LID_FREEZE_FRAME: u8 = 0x6C; }
pub mod tp20 { pub fn hex_bytes(b: &[u8]) -> String { b.iter().map(|v| format!("{v:02X}")).collect::<Vec<_>>().join(" ") } }
fn main() -> std::result::Result<(), Box<dyn std::error::Error>> {
    let mut raw = String::new(); io::stdin().take(65537).read_to_string(&mut raw)?;
    let data: Value = serde_json::from_str(&raw)?;
    let result = match data["operation"].as_str() {
        Some("faults") => {
            let entries: Vec<[u16;2]> = serde_json::from_value(data["entries"].clone())?;
            if entries.len() > 64 || entries.iter().any(|v| v[1] > 255) { return Err("Invalid faults".into()); }
            json!({"faults":entries.iter().map(|e| { let f=faults::Fault::new(e[0],e[1] as u8); json!({"raw":f.raw,"code":f.code_text(),"status":f.status,"intermittent":f.intermittent(),"status_text":f.status_text()}) }).collect::<Vec<_>>()})
        },
        Some("group") => {
            let bytes: Vec<u8> = serde_json::from_value(data["bytes"].clone())?;
            if bytes.is_empty() || bytes.len()>12 || bytes.len()%3!=0 { return Err("Whole cells required".into()); }
            json!({"cells":blocks::decode_group(&bytes).iter().map(|c|json!({"value":c.value,"unit":c.unit,"known":c.known,"formula":c.formula})).collect::<Vec<_>>()})
        },
        Some("freeze_frame") => {
            let bytes: Vec<u8> = serde_json::from_value(data["bytes"].clone())?;
            if bytes.len()<9 || bytes.len()>512 { return Err("Invalid freeze frame length".into()); }
            let f=faults::decode_freeze_frame(&bytes)?;
            json!({"priority":f.priority,"frequency":f.frequency,"driving_cycle":f.driving_cycle,"mileage_km":f.mileage_km,"timestamp":f.timestamp,"raw":f.raw})
        },
        _=>return Err("Unknown operation".into())
    };
    println!("{result}"); Ok(())
}
