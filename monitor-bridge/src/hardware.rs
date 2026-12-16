use std::collections::BTreeMap;
use std::io;
use std::net::{SocketAddr,UdpSocket};
use std::thread;
use std::time::{Duration,Instant};
use crate::wire;
use crate::AUXS;

pub trait Hardware: Send {
    fn snapshot(&mut self)->io::Result<BTreeMap<u16,u16>>;
    fn write(&mut self,channel:u8,aux:u8,db:f64)->io::Result<f64>;
}
pub fn register(channel:u8,aux:u8)->Option<u16>{
    (channel<26 && AUXS.contains(&aux)).then(||0x40+channel as u16*0x3e+0x0d+aux as u16-1)
}
pub fn registers()->Vec<u16>{
    let mut out:Vec<_>=AUXS.iter().flat_map(|&aux|(0..26).map(move|ch|register(ch,aux).unwrap())).collect();out.sort_unstable();out
}
pub fn decode_db(raw:u16)->f64{let mag=raw&0x3fff;if mag==0{-120.0}else{((mag as f64-1200.0)/10.0).clamp(-120.0,10.0)}}
pub fn encode_db(original:u16,db:f64)->io::Result<u16>{
    if !db.is_finite() || !(-120.0..=0.0).contains(&db){return Err(io::Error::new(io::ErrorKind::InvalidInput,"invalid level"));}
    let mag=if db<=-119.5{0}else{((db*10.0).round() as i32+1200) as u16};Ok((original&0xc000)|mag)
}
pub fn verified(data:&[u8])->Option<(u8,&[u8])>{
    if data.len()<5{return None;}
    let offset=if data[1]==255&&data[2]==255{262}else{data[1] as usize};
    if data.len()!=offset+2{return None;}
    wire::parse_frame(data)
}
pub fn parse_registers(data:&[u8])->BTreeMap<u16,u16>{
    let Some((6,payload))=verified(data) else{return BTreeMap::new();};
    if payload.len()%4!=0{return BTreeMap::new();}
    payload.chunks_exact(4).filter_map(|p|{let reg=u16::from_be_bytes([p[0],p[1]]);let val=u16::from_be_bytes([p[2],p[3]]);registers().contains(&reg).then_some((reg,val))}).collect()
}
fn timeout()->io::Error{io::Error::new(io::ErrorKind::TimedOut,"mixer response not confirmed")}
pub struct UdpHardware { socket:UdpSocket,target:SocketAddr }
impl UdpHardware {
    pub fn new(target:SocketAddr)->io::Result<Self>{
        let socket=UdpSocket::bind("0.0.0.0:0")?;socket.set_read_timeout(Some(Duration::from_millis(120)))?;Ok(Self{socket,target})
    }
    fn identify(&self)->io::Result<()>{
        self.socket.send_to(&wire::build_frame(0,&[0]),self.target)?;
        let end=Instant::now()+Duration::from_millis(1200);let mut buf=[0;4096];
        while Instant::now()<end {
            match self.socket.recv_from(&mut buf){
                Ok((n,peer)) if peer==self.target=>{
                    if let Some((0,p))=verified(&buf[..n]){if p.len()>=5 && p[1..3]==[0xe0,1]{return Ok(());}}
                },
                Ok(_)=>{},
                Err(e) if [io::ErrorKind::WouldBlock,io::ErrorKind::TimedOut].contains(&e.kind())=>{},
                Err(e)=>return Err(e),
            }
        }Err(timeout())
    }
    fn read(&self,reg:u16)->io::Result<u16>{
        self.socket.send_to(&wire::build_param_read_frame(&[reg]),self.target)?;
        let end=Instant::now()+Duration::from_millis(1200);let mut buf=[0;4096];
        while Instant::now()<end {
            match self.socket.recv_from(&mut buf){
                Ok((n,peer)) if peer==self.target=>{if let Some(&value)=parse_registers(&buf[..n]).get(&reg){return Ok(value);}},
                Ok(_)=>{},
                Err(e) if [io::ErrorKind::WouldBlock,io::ErrorKind::TimedOut].contains(&e.kind())=>{},
                Err(e)=>return Err(e),
            }
        }Err(timeout())
    }
}
impl Hardware for UdpHardware {
    fn snapshot(&mut self)->io::Result<BTreeMap<u16,u16>>{
        let regs=registers();self.socket.send_to(&wire::build_param_read_frame(&regs),self.target)?;
        let end=Instant::now()+Duration::from_millis(700);let mut buf=[0;4096];let mut values=BTreeMap::new();
        while Instant::now()<end {
            match self.socket.recv_from(&mut buf){
                Ok((n,peer)) if peer==self.target=>{values.extend(parse_registers(&buf[..n]));if values.len()==regs.len(){break;}},
                Ok(_)=>{},
                Err(e) if [io::ErrorKind::WouldBlock,io::ErrorKind::TimedOut].contains(&e.kind())=>{},
                Err(e)=>return Err(e),
            }
        }Ok(values)
    }
    fn write(&mut self,channel:u8,aux:u8,db:f64)->io::Result<f64>{
        let reg=register(channel,aux).ok_or_else(||io::Error::new(io::ErrorKind::InvalidInput,"invalid destination"))?;
        encode_db(0,db)?;self.identify()?;
        let original=self.read(reg)?;let target=encode_db(original,db)?;
        self.socket.send_to(&wire::build_param_write_frame(&[(reg,target)]),self.target)?;
        let end=Instant::now()+Duration::from_millis(1500);
        while Instant::now()<end {let actual=self.read(reg)?;if actual==target{return Ok(decode_db(actual));}thread::sleep(Duration::from_millis(50));}
        Err(timeout())
    }
}
pub struct SimHardware { pub values:BTreeMap<u16,u16> }
impl Default for SimHardware{fn default()->Self{Self{values:registers().into_iter().map(|reg|(reg,0)).collect()}}}
impl Hardware for SimHardware {
    fn snapshot(&mut self)->io::Result<BTreeMap<u16,u16>>{Ok(self.values.clone())}
    fn write(&mut self,channel:u8,aux:u8,db:f64)->io::Result<f64>{
        let reg=register(channel,aux).ok_or_else(||io::Error::new(io::ErrorKind::InvalidInput,"invalid destination"))?;
        let target=encode_db(self.values[&reg],db)?;self.values.insert(reg,target);Ok(decode_db(target))
    }
}
