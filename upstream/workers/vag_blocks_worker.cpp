// GPL-3.0-or-later worker. The generated decoder comes from VAG Blocks.
#include "vag_blocks_worker.h"
#include <iostream>
int main() {
    std::string raw((std::istreambuf_iterator<char>(std::cin)),std::istreambuf_iterator<char>());
    if(raw.size()>65536)return 1;
    QJsonParseError error;
    auto doc=QJsonDocument::fromJson(QByteArray::fromStdString(raw),&error);
    if(error.error!=QJsonParseError::NoError||!doc.isObject())return 1;
    auto cells=doc.object().value("cells").toArray();
    if(cells.empty()||cells.size()>4)return 1;
    QJsonArray out;
    const QSet<int> known={1,4,7,8,16,17,18,20,21,22,23,26,33,34,35,37,39,49,51,54,55};
    for(auto input:cells){
        auto cell=input.toArray();if(cell.size()!=3)return 1;
        for(auto b:cell){if(!b.isDouble()||b.toDouble()!=b.toInt(-1)||b.toInt(-1)<0||b.toInt()>255)return 1;}
        QString unit;int id=cell[0].toInt();
        auto value=kwp2000::decodeBlockData(id,cell[1].toInt(),cell[2].toInt(),unit);
        bool supported=known.contains(id);
        out.append(QJsonObject{{"formula",id},{"known",supported},{"value",supported?QJsonValue::fromVariant(value):QJsonValue(cell[1].toInt()*256+cell[2].toInt())},{"unit",supported?unit:"raw"}});
    }
    std::cout<<QJsonDocument(QJsonObject{{"cells",out}}).toJson(QJsonDocument::Compact).constData()<<std::endl;
}
