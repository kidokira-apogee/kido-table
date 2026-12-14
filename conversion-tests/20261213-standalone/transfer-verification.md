# 転送・復元一気通貫検証記録

## 入力・変換
- 入力Excel：20261213(2).xlsx
- 入力SHA-256：c54053be849415b30478d885a847e3162fffc8719b9801178f35de6efcdc476b
- 12シート、12レース、181頭
- 数式セル：0
- 近3走、基本情報、血統、DATA表示項目、コメント、Excel色をJSON化
- 1週前コメント：9件
- イチ押し：24件
- コメント監査：190件。明確な末尾記者署名179件のみ除外
- 変換スクリプト再実行時のJSON SHA-256・gzip SHA-256は初回生成物と完全一致

## アーカイブ
- JSON：1,371,375 bytes
- gzip：154,078 bytes
- Base64テキスト：205,440文字
- 分割：9ファイル（各パート25,000文字以下）
- JSON SHA-256：918042534a172761cb02b1dd4f5a872d33f3d9d36ff3658cf8efde546bf46947
- gzip SHA-256：4c4436a4088ea3cf6c472c1696b6d67f8eb705271181f34f15d2d4ee536ad597

## GitHub転送
- リポジトリ：kidokira-apogee/kido-table
- テストブランチ：excel-conversion-test-20261215
- 検証対象コミット（Actions成功時のHEAD）：2598ddb5115385825a4fb86c93a1cd5ecb16f045
- 分割パート9件と補助ファイル8件、合計17ファイルをGitHubから再取得
- 全17ファイルのGit Blob SHAが転送前の期待値と一致
- manifestは全パート転送・再取得照合後に別コミットで追加

## GitHub Actions
- 実行ID：49411136102
- 結果：success
- 実施内容：パートSHA-256、Git Blob SHA、Base64連結、gzip展開、JSON解析、manifest照合、race ID・頭数・馬番照合、既存structured-renderer.jsによる12レースのHTML生成、Excel色のHTML反映確認
- 成功ログ：PASS: 12 races / 181 horses

## 本番への影響
- main HEAD：ca14cf65764d713df04507b87d48a8207866df40（検証前後で不変）
- 本番manifest変更なし
- main反映なし、PR作成なし、Pagesデプロイなし
- 元ExcelはGitHubへ転送していない
- テストデータは独立ブランチ内のみ。公開していない。

## 未確定・未実施
- Excelに右回り・左回りの明示値がないため、race.directionとtopSummary.turnRecordは未設定。右回り・左回り双方のDATAは保持。
- 現行Web表示マッピングが確定していないDATA列は、元セル番地付きでsourceRawに保持し、意味を推測していない。
- 実ブラウザでのPC・スマートフォン視覚確認、Pages公開確認は未実施（今回の目的は非公開の一気通貫試験）。