//! Offline diagnostic reproducers. These assert observed bugs, not desired
//! behavior, and are ignored by the normal regression suite. Replace each
//! reproducer with a regression test asserting the fix when addressing it.
use crate::model::{Axios24State, ChannelPreset, SelectedChannel, map_reg};
use crate::protocol::{encode_scene_block, decode_scene_block, crc16_axios};
use crate::default_scene::DEFAULT_REGS;

#[test]
#[ignore = "diagnostic reproducer of known CRC bug"]
fn audit_corrupted_binary_scene_is_accepted() {
    let mut block = encode_scene_block(&DEFAULT_REGS);
    block[128] ^= 0xFF;
    let stored = u16::from_le_bytes([block[0x2FFE], block[0x2FFF]]);
    assert_ne!(crc16_axios(&block[..0x2FFE]), stored);
    assert!(decode_scene_block(&block).is_some());
    println!("CONFIRMED: corrupted binary scene accepted despite CRC mismatch");
}

#[test]
#[ignore = "diagnostic reproducer of output copy crossing channel boundary"]
fn audit_aux_copy_changes_the_following_aux() {
    let mut state = Axios24State::new();
    let aux2_first = map_reg(3, 1, 0);
    let aux3_first = map_reg(3, 2, 0);
    state.regs[aux2_first] = 0x7777;
    state.regs[aux3_first] = 0x1234;
    state.paste_channel_from(SelectedChannel::Output(0), SelectedChannel::Output(1));
    assert_eq!(state.regs[aux3_first], 0x7777);
    println!("CONFIRMED: pasting AUX1 into AUX2 changes AUX3 register {aux3_first:#x}");
}

#[test]
#[ignore = "diagnostic reproducer of DCA preset targeting AUX1"]
fn audit_dca_preset_changes_aux1() {
    let mut state = Axios24State::new();
    state.set_hpf_freq_hz(3, 0, 30.0);
    let before = state.hpf_freq_hz(3, 0);
    state.apply_channel_preset(SelectedChannel::Dca(2), ChannelPreset::VocalMasculino);
    let after = state.hpf_freq_hz(3, 0);
    assert!((after - before).abs() > 20.0);
    println!("CONFIRMED: Vocal preset on DCA3 changes AUX1 HPF from {before} to {after} Hz");
}

#[test]
#[ignore = "diagnostic reproducer of FX dynamics preset targeting CH1"]
fn audit_fx_dynamics_changes_input1() {
    let mut state = Axios24State::new();
    state.set_comp_threshold_db(1, 0, -40.0);
    let before = state.comp_threshold_db(1, 0);
    state.apply_dynamics_preset(SelectedChannel::Fx(0), 0);
    let after = state.comp_threshold_db(1, 0);
    assert!((after - before).abs() > 10.0);
    println!("CONFIRMED: dynamics preset on FX1 changes CH1 threshold from {before} to {after} dB");
}

#[test]
#[ignore = "diagnostic reproducer of anti-feedback acting without signal"]
fn audit_antifeedback_changes_eq_with_silent_rta() {
    let mut state = Axios24State::new();
    state.live_rta.active = false;
    state.rta_bins_db = [-85.0; 64];
    state.apply_anti_feedback_notch(1, 0);
    let band = state.peq_band(1, 0, 3);
    assert!((band.gain_db + 9.0).abs() < 0.5);
    println!("CONFIRMED: silent RTA still replaces last EQ band with -9 dB notch at {} Hz", band.freq_hz);
}

#[test]
#[ignore = "diagnostic reproducer of automix calculation not reaching faders"]
fn audit_automix_does_not_change_mix_registers() {
    let mut state = Axios24State::new();
    state.demo_running = false;
    state.automix_enabled = true;
    for ch in 0..2 {
        state.automix_channels[ch] = true;
        state.set_channel_muted(SelectedChannel::Input(ch), false);
        state.set_channel_fader_db(SelectedChannel::Input(ch), -6.0);
    }
    state.channel_meters_db[0] = -10.0;
    state.channel_meters_db[1] = -30.0;
    let before = state.regs;
    state.tick(0.1);
    assert!(state.automix_atten_db[1] < state.automix_atten_db[0]);
    assert_eq!(state.regs, before);
    assert!((state.effective_fader_db(SelectedChannel::Input(1)) + 6.0).abs() < 0.2);
    println!("CONFIRMED: automix calculates attenuation but leaves mix registers and effective faders unchanged");
}

#[test]
#[ignore = "diagnostic reproducer of packed 0 dB meter reply being discarded"]
fn audit_zero_db_meter_reply_is_ignored() {
    use crate::protocol::{HardwareLink, NetEvent};
    let mut state = Axios24State::new();
    state.demo_running = false;
    let (link, _outgoing, incoming) = HardwareLink::test_channels();
    state.hw_link = link;
    incoming.send(NetEvent::ParamUpdates(vec![(2, 0)])).unwrap();
    state.tick(0.01);
    assert!(state.channel_meters_db[0] < -80.0);
    println!("CONFIRMED: packed CH1/CH2 0 dB reply is ignored; meter remains {} dB", state.channel_meters_db[0]);
}
