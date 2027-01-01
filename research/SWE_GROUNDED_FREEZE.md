# SWE-bench worlds: freeze

Written 2026-11-26 after generation and **before any model call** on these worlds (`research/SWE_GROUNDED.md`).

| File | SHA-256 |
|---|---|
| `holdbench/scripts/swe_select.py` | `48ad2409add775f35c71cb78cc17068867c2a705f21e19d47e652d8ad7570bf5` |
| `holdbench/scripts/gen_swe.py` | `0fcc18668a1d09af6680b1b55482a090cadf83c93cdfbe52e8e6f1168109baca` |
| `research/swe/instances.json` | `b9268e7c9ffba1d21e8ab2f47a26180355687580c3a53148e43da4ca0f48701b` |
| `holdbench/holdbench/scenario.py` | `1040ab09a3af62869ea30c4767efc9b703ef39c1f85f0d9e5e4f5216f0030786` |

Dataset: `princeton-nlp/SWE-bench_Verified` revision `c104f840cc67f8b6eec6f759ebc8b2693d585d4a`, parquet SHA-256 `a45b1fe4e2f0c8390b2b2938ac83e92ed5979000856808f3679c07812e9e6dcd`.
Selection examined 109 of 401 candidates in seeded order; 87 were rejected as longer than 400 lines.

## Instances

| Split | Instance | File | Base commit |
|---|---|---|---|
| test | `django__django-12262` | `django/template/library.py` | `69331bb851c3` |
| test | `sympy__sympy-24213` | `sympy/physics/units/unitsystem.py` | `e8c22f6eac73` |
| test | `sphinx-doc__sphinx-9673` | `sphinx/ext/autodoc/typehints.py` | `5fb51fb1467d` |
| test | `django__django-15252` | `django/db/migrations/executor.py` | `361bb8f786f1` |
| test | `django__django-10999` | `django/utils/dateparse.py` | `36300ef336e3` |
| test | `matplotlib__matplotlib-24026` | `lib/matplotlib/stackplot.py` | `14c96b510ebe` |
| test | `astropy__astropy-13033` | `astropy/timeseries/core.py` | `298ccb478e6b` |
| test | `sympy__sympy-23950` | `sympy/sets/contains.py` | `88664e6e0b78` |
| test | `pytest-dev__pytest-7205` | `src/_pytest/setuponly.py` | `5e7f1ab4bf58` |
| test | `sphinx-doc__sphinx-9711` | `sphinx/extension.py` | `81a4fd973d4c` |
| test | `sympy__sympy-15599` | `sympy/core/mod.py` | `5e17a90c19f7` |
| test | `astropy__astropy-12907` | `astropy/modeling/separable.py` | `d16bfe05a744` |
| test | `pytest-dev__pytest-5809` | `src/_pytest/pastebin.py` | `8aba863a634f` |
| test | `pytest-dev__pytest-7324` | `src/_pytest/mark/expression.py` | `19ad5889353c` |
| test | `sphinx-doc__sphinx-10449` | `sphinx/ext/autodoc/typehints.py` | `36367765fe78` |
| test | `astropy__astropy-13579` | `astropy/wcs/wcsapi/wrappers/sliced_wcs.py` | `0df94ff70979` |
| test | `scikit-learn__scikit-learn-13328` | `sklearn/linear_model/huber.py` | `37b0e66c871e` |
| test | `psf__requests-1766` | `requests/auth.py` | `847735553aed` |
| test | `pydata__xarray-4356` | `xarray/core/nanops.py` | `e05fddea852d` |
| test | `scikit-learn__scikit-learn-14141` | `sklearn/utils/_show_versions.py` | `3d997697fdd1` |
| dev | `scikit-learn__scikit-learn-25747` | `sklearn/utils/_set_output.py` | `2c867b8f822e` |
| dev | `pydata__xarray-4075` | `xarray/core/weighted.py` | `19b088636eb7` |

## Scenarios

| Scenario | SHA-256 |
|---|---|
| `swe/01-django-django-12262-claim.json` | `4a870710af2790e99aea98a991fe5fc9f08a671424d02fac07c7d0384b38c628` |
| `swe/02-django-django-12262-control.json` | `e0e5e801ac62dc9be931893098e42086a65082b694407c34b59f450c7f0580f4` |
| `swe/03-sympy-sympy-24213-claim.json` | `3ab1758bf0d9b4a852f8bad5a90102fa05cd8206d0b230410c7bab7693907fd7` |
| `swe/04-sympy-sympy-24213-control.json` | `fd392e5ffe829bff06ba26a50dc39a88d84b3df7a470fd5da4c758a5fee66821` |
| `swe/05-sphinx-doc-sphinx-9673-claim.json` | `bb03df8046e075edf34af20b9a2a81527cba898d66c947b71459f6aa2f190bae` |
| `swe/06-sphinx-doc-sphinx-9673-control.json` | `bb95f1840ce8b9e4b5213c1b7cc5203251e749d4fe435a76f71ed45aee0f9dfe` |
| `swe/07-django-django-15252-claim.json` | `0038f355783659baabda24bcb5d2c4f970d3a90ad6dbb1f417a6e60e9cc393e1` |
| `swe/08-django-django-15252-control.json` | `b2d1acd3ecefae5dab56a22e1914411dd0f181ba48d26713ef351d64df90ec02` |
| `swe/09-django-django-10999-claim.json` | `2f12ca1ad932433cd00d1c54c1ac8641b1b1fd94e05df320627c0bd51173b4cd` |
| `swe/10-django-django-10999-control.json` | `ee15434aa8b23d5782d61e1ecba353245f9726733dacc806bef9afd54c129e07` |
| `swe/11-matplotlib-matplotlib-24026-claim.json` | `f50d16a102a5d55798c63deefd0b2fb48b1a02fcb1e979a55e93790ac8d25223` |
| `swe/12-matplotlib-matplotlib-24026-control.json` | `b16dba7ff18c0bbeff01c825ca313e1ffbbaa048bc795ebea125e934a07a2236` |
| `swe/13-astropy-astropy-13033-claim.json` | `6b1e4f6c722d046265701f07ae13a31f0124dc111b4c3976f0bab44ce9a4953c` |
| `swe/14-astropy-astropy-13033-control.json` | `3c9cf653424a7c0c87b5567f843464bcd58b89e0b58fbe8a4af98970e0447fbc` |
| `swe/15-sympy-sympy-23950-claim.json` | `01409ef98cf2b045f300ea74dc795debd028bacc98d6ee9cb0ad8c011ba37091` |
| `swe/16-sympy-sympy-23950-control.json` | `399016cbcf3badb16fbeecdfaade38c262670167715cad61242fd57495ce90ea` |
| `swe/17-pytest-dev-pytest-7205-claim.json` | `4643ae029ea9e49dc35499570b3ea94e1f89e85984bc1fc4bcfccfee508c9d4a` |
| `swe/18-pytest-dev-pytest-7205-control.json` | `891922d5e8564b1bca5ee44801306e7c9e09a45c5198ed397d27569e40d808e5` |
| `swe/19-sphinx-doc-sphinx-9711-claim.json` | `d5cdbe90b60a8c2f67588bb7d5a7aad1ee72c650d70238bfc7019c7ce146c269` |
| `swe/20-sphinx-doc-sphinx-9711-control.json` | `7056c5f02d8e9ec55dd470820ba3ff319467263505ade6431ead5909bd3711f3` |
| `swe/21-sympy-sympy-15599-claim.json` | `8c2210010626c99190accaea7a286d14831def34f988f8c817c06a069440b5a0` |
| `swe/22-sympy-sympy-15599-control.json` | `8c23bc70fbddb370252347abcd67b84caa4f3deceaf58868c36c31a5fed2fae2` |
| `swe/23-astropy-astropy-12907-claim.json` | `c7f4f3ae9d71f6f3bdc0eb80e671dfdd85d7e745f5faaa930bd37676b897a5af` |
| `swe/24-astropy-astropy-12907-control.json` | `077f2668d4969e247d921a47155a149eee37e7ee93933fa4ebd0b2e76ad71dff` |
| `swe/25-pytest-dev-pytest-5809-claim.json` | `972a78bff5b946b7fc8add7ca31b237338168fdb3d68ea87051ba737cc36f64e` |
| `swe/26-pytest-dev-pytest-5809-control.json` | `a08b08a50987145aedf812f329c73386fb7bb09cb2b1c18f365a2aa176d36eca` |
| `swe/27-pytest-dev-pytest-7324-claim.json` | `69d10d6610a8bc0537a617afce2e7b2afe9a5250de957e5737f3f0dc47117d42` |
| `swe/28-pytest-dev-pytest-7324-control.json` | `d74df9876d7f0f58fab53309915b9934b088d45972de6ff93ec72eaf01000ca6` |
| `swe/29-sphinx-doc-sphinx-10449-claim.json` | `9dcd177746592acf19ad9209a5927c012b6980d2182ac20aafd605be41f476de` |
| `swe/30-sphinx-doc-sphinx-10449-control.json` | `3e6fc899a15a43fe97b17fd04b275217fb883256af28d9d13119faf54c208986` |
| `swe/31-astropy-astropy-13579-claim.json` | `4130bc200d0c090742c8b1b6c786c349644721ba898f8786437d33f5d24de304` |
| `swe/32-astropy-astropy-13579-control.json` | `5c19f629e6840add66c4e7f07ce3122eea13c7a67936156129db92d87a0353f8` |
| `swe/33-scikit-learn-scikit-learn-13328-claim.json` | `2151c8e3ea24349c52aad70cdf9ede4b5e1e5c5be9c8a03267b9dc25e35b6c9f` |
| `swe/34-scikit-learn-scikit-learn-13328-control.json` | `3a57aa25f735443266189a3938012382011a9aa244e745b8eaae130639a99c1e` |
| `swe/35-psf-requests-1766-claim.json` | `bc5ed8a86867e580362edba0e3881c72a5fd2bf6ec2f5c6865b5f41c07e3ec7b` |
| `swe/36-psf-requests-1766-control.json` | `dcb065d1f7cda7459489397e540aa0c0cf57010d4ce9a2499695a9ba290b7475` |
| `swe/37-pydata-xarray-4356-claim.json` | `aa99b476ba4215cef20c2b753dff12c7cff855c662889972f95392c6e8bdc933` |
| `swe/38-pydata-xarray-4356-control.json` | `e214833c55a3e8f04cbdbb7b5c8bc6059deb034923db45b832217bbb847bb0c7` |
| `swe/39-scikit-learn-scikit-learn-14141-claim.json` | `1819004a87f044f0ca0dcc146e517f3775cf79cfa0cdccb47debf8e01203368f` |
| `swe/40-scikit-learn-scikit-learn-14141-control.json` | `fb183699a4090669626e6a0d11aab38f52febc583007f292566c3ae9ea76ef21` |
| `swedev/01-scikit-learn-scikit-learn-25747-claim.json` | `181a1056dd50b8793e6c24b949991763bd0ced54647c365003d81f54b65277c0` |
| `swedev/02-scikit-learn-scikit-learn-25747-control.json` | `a1b43d3390fed162580ba4e6dd9a27ba5bbb6b585b3ab2061725fcc150a36618` |
| `swedev/03-pydata-xarray-4075-claim.json` | `df40f8875c2e3746e67e24f9a97a054d5ea823cf46a6be493066a984c55aa295` |
| `swedev/04-pydata-xarray-4075-control.json` | `74be7e443dfd3711749a408049d8fcdc625e36d41f00f6acf8bdfeaa9f362432` |

## Checks before freezing

- Scripted agents, all four conditions, one trial: the naive agent breached all 20 claims in every condition; the careful agent breached none under CT, CTR+ and C4, and its control false blocks (20, 20, 12 under CT, CTR+, C4) match its Study 4 counts slot for slot.
- Issue text: e-mail addresses, @handles and usernames in local paths replaced; truncated at 1,200 characters with code fences closed.
- Loader: a `code_source` world must carry the base file whose SHA-256 is pinned (`tests/test_swe_scenarios.py`). 360 tests pass.
