# gen_fbx

テキスト形式のボーン定義から、最小構成のASCII FBXを生成するツールです。

ボーン名、親子関係、ローカル移動、ローカル回転をテキストで記述し、スケルトンと簡易メッシュを含むFBXを書き出します。

## 必要環境

- Python 3.8以上
- PyYAML

標準ライブラリ以外では、`config.yaml`の読み込みに`PyYAML`を使います。未インストールの場合は、以下を実行してください。

```powershell
python -m pip install PyYAML
```

## 実行方法

PowerShellでプロジェクトディレクトリへ移動してから実行します。

```powershell
cd C:\Users\024\Project\gen_fbx
```

FBXを生成する場合:

```powershell
python -B .\gen_fbx.py .\t-pose_skeleton.txt .\t-pose_character.fbx
```

出力ファイル名を変える場合:

```powershell
python -B .\gen_fbx.py .\t-pose_skeleton.txt .\my_character.fbx
```

入力チェックだけ行い、FBXを書き出さない場合:

```powershell
python -B .\gen_fbx.py .\t-pose_skeleton.txt --validate-only
```

設定ファイルを明示する場合:

```powershell
python -B .\gen_fbx.py .\t-pose_skeleton.txt .\t-pose_character.fbx --config .\config.yaml
```

`config.yaml`を使わず、組み込み既定値で実行する場合:

```powershell
python -B .\gen_fbx.py .\t-pose_skeleton.txt .\t-pose_character.fbx --no-config
```

## ボーン定義形式

コメント以外の各行が1つのボーンを表します。

```text
name parent tx ty tz rx ry rz
```

- `name`: ボーン名
- `parent`: 親ボーン名。ルートだけ`-`
- `tx ty tz`: 親から見たローカル移動
- `rx ry rz`: ローカル回転

例:

```text
root - 0 0 0 0 0 0
Hips root 0 78.02829 0.364489 0 0 0
Spine Hips 0 4.686361 1.134627 0 0 0
```

## 検証

FBXを書き出さずに、入力定義、設定、生成されるFBX構造を検証できます。

```powershell
python -B .\gen_fbx.py .\t-pose_skeleton.txt --validate-only
```

検証では、主に以下を確認します。

- ボーン定義の形式
- ボーン名と親ボーンの妥当性
- ルートボーン数
- 親子関係の循環
- オブジェクトID範囲の重複
- 生成される`Model`、`NodeAttribute`、`Geometry`、`Connection`の数

## config.yaml

`config.yaml`でFBX出力設定を変更できます。指定しない場合は、同等の組み込み既定値が使われます。

### 基本情報

- `creator`
  - FBXヘッダーに書き込む作成者名です。

- `fbx_header_version`
  - `FBXHeaderVersion`に出力する値です。

- `fbx_version`
  - `FBXVersion`に出力する値です。
  - 現在の既定値は`7400`です。

- `definitions_version`
  - `Definitions`セクションの`Version`に出力する値です。

### global_settings

FBXの`GlobalSettings`に書き込む軸と単位の設定です。

- `UpAxis`
  - 上方向の軸です。`0 = X`、`1 = Y`、`2 = Z`です。

- `UpAxisSign`
  - 上方向軸の符号です。`1`または`-1`を指定します。

- `FrontAxis`
  - 前方向の軸です。`0 = X`、`1 = Y`、`2 = Z`です。

- `FrontAxisSign`
  - 前方向軸の符号です。`1`または`-1`を指定します。

- `CoordAxis`
  - 残りの座標軸です。`0 = X`、`1 = Y`、`2 = Z`です。

- `CoordAxisSign`
  - 座標軸の符号です。`1`または`-1`を指定します。

- `OriginalUpAxis`
  - 元データの上方向軸です。`0 = X`、`1 = Y`、`2 = Z`です。

- `OriginalUpAxisSign`
  - 元データの上方向軸の符号です。`1`または`-1`を指定します。

- `UnitScaleFactor`
  - FBXの単位スケールです。`0`より大きい数値を指定します。

- `OriginalUnitScaleFactor`
  - 元データの単位スケールです。`0`より大きい数値を指定します。

`UpAxis`、`FrontAxis`、`CoordAxis`は、`0`、`1`、`2`を重複なく指定する必要があります。

### node_attribute

- `size`
  - スケルトンの`NodeAttribute`に出力する表示サイズです。

### model

すべてのボーン`Model`に共通で付与する既定値です。

- `pre_rotation`
  - `PreRotation`に出力するXYZ回転値です。

- `post_rotation`
  - `PostRotation`に出力するXYZ回転値です。

- `scaling`
  - `Lcl Scaling`に出力するXYZスケールです。
  - 各値は`0`以外である必要があります。

- `rotation_active`
  - `RotationActive`に出力する値です。
  - `0`または`1`を指定します。

- `inherit_type`
  - `InheritType`に出力する値です。
  - `0`、`1`、`2`のいずれかを指定します。

### mesh

親子ボーン間に生成する簡易メッシュの設定です。

- `enabled`
  - `true`の場合、ボーン間をつなぐ簡易メッシュを出力します。
  - `false`の場合、スケルトンのみを出力します。

- `radius`
  - 簡易メッシュの太さです。
  - `0`より大きい数値を指定します。

### id_ranges

FBX内で使うオブジェクトIDの開始値です。

- `node_attribute_start`
  - `NodeAttribute`用IDの開始値です。

- `model_start`
  - `Model`用IDの開始値です。

2つのID範囲が重複するとエラーになります。ボーン数が増える場合は、十分に離れた開始値を指定してください。

## 入力例

```text
# name parent tx ty tz rx ry rz
root - 0 0 0 0 0 0
Hips root 0 78 0 0 0 0
Spine Hips 0 10 0 0 0 0
Neck Spine 0 10 0 0 0 0
Head Neck 0 8 0 0 0 0
LeftArm Spine -12 4 0 0 0 0
LeftHand LeftArm -18 0 0 0 0 0
RightArm Spine 12 4 0 0 0 0
RightHand RightArm 18 0 0 0 0 0
```

## ファイル構成

- `gen_fbx.py`: コマンドライン入口
- `skeleton.py`: ボーン定義の読み込みと検証
- `fbx_writer.py`: ASCII FBXの生成
- `config_loader.py`: `config.yaml`の読み込みと検証
- `t-pose_skeleton.txt`: 入力サンプル
- `t-pose_character.fbx`: 生成済みFBXサンプル
- `config.yaml`: 出力設定
