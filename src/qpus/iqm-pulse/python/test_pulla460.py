# Author: Jorge Echavarria
"""Actual Pulla 12.0.4 submission and result mapping with mock server, no network."""
from types import SimpleNamespace
from unittest.mock import Mock
from pathlib import Path
import numpy as np
import pytest
import uuid
from iqm.pulla.pulla import Pulla
from iqm.iqm_server_client.models import JobData, JobStatus
from iqm.cpc.interface.compiler import HeraldingMode
from exa.common.data.setting_node import SettingNode
from translator import lower, synthetic_binding, FIXTURE
from generate import render

@pytest.mark.parametrize('amp', [.1,.2])
@pytest.mark.parametrize('native', [False, True])
def test_submit_playlist_and_result(amp, native):
    b = synthetic_binding()
    source = (Path(__file__).parent/'native-output'/f'amp_{amp}.ll').read_text() if native else render(dict(FIXTURE,amplitude=amp),'02_single_pulse')
    _, playlist, _, _ = lower(source,b)
    assert playlist.view()[0][b.drive][0].scale_i == amp
    key = b.readout_instruction.acquisitions[0].label
    client = Mock(spec=['get_duts','submit_sweep','get_job','get_job_artifact_sweep_results'])
    ident = uuid.uuid4()
    client.get_duts.return_value = [SimpleNamespace(label='synthetic-only')]
    client.submit_sweep.return_value = JobData(id=ident,status=JobStatus.WAITING)
    client.get_job.return_value = JobData(id=ident,status=JobStatus.COMPLETED)
    client.get_job_artifact_sweep_results.return_value = {key:[np.array([0,1,1,0])]}
    # Bypass network constructor; exercise real SDK method with fake transport.
    pulla = Pulla.__new__(Pulla)
    pulla._iqm_server_client = client
    pulla._component_channels = {b.component:{'drive':b.drive,'readout':b.readout}}
    settings = SettingNode('')
    ctx = {'readout_mappings':[{'r0':(key,)}],
           'options':SimpleNamespace(heralding_mode=HeraldingMode.NONE)}
    job = pulla.submit_playlist(playlist,settings,context=ctx)
    sweep = client.submit_sweep.call_args.args[0]
    assert sweep.playlist == playlist
    assert sweep.return_parameters == [key]
    assert sweep.dut_label == 'synthetic-only'
    assert job.status == JobStatus.WAITING
    assert job.result() == [{'r0':[[0],[1],[1],[0]]}]
    client.get_job_artifact_sweep_results.assert_called_once_with(ident)
