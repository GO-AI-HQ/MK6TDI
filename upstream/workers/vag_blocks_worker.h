#include <QtCore>
#include <cstdlib>
class kwp2000 {
public:
    static QVariant decodeBlockData(quint8 id, quint8 a, quint8 b, QString &units);
};
